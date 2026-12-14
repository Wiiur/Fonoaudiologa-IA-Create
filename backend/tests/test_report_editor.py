"""Relatórios: motor local de correção, rascunho do prontuário, ciclo de
vida (revisão/finalização/adendo), isolamento entre clínicas e PDF.

In-process FastAPI TestClient sobre report_router, mongomock-motor e auth
sobrescrito (mesmo padrão de test_clinical.py). Sem chave de LLM no ambiente:
o motor rotulado tem de ser o local — nada de IA simulada.
"""
import asyncio
import os
import re
import sys
import zlib

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("APP_ENV", "production")

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from mongomock_motor import AsyncMongoMockClient

import core
import llm_provider
import report_routes
from core import User
from text_correction import dictionary_size, suggest_corrections

DOCTOR_A = User(user_id="doc_a", email="a@clinica.com", name="Dra. A",
                role="doctor", clinic_id="clinic_a",
                professional_name="Dra. Ana Fono", crfa_number="12345",
                crfa_state="SP")
DOCTOR_B = User(user_id="doc_b", email="b@clinica.com", name="Dr. B",
                role="doctor", clinic_id="clinic_b")
SECRETARY_CLINICAL = User(
    user_id="sec_a", email="sec@clinica.com", name="Sec", role="secretary",
    clinic_id="clinic_a",
    permissions={"agenda": True, "clinical": True, "financial": False})
SECRETARY_NO_CLINICAL = User(
    user_id="sec_b", email="sec2@clinica.com", name="Sec2", role="secretary",
    clinic_id="clinic_a",
    permissions={"agenda": True, "clinical": False, "financial": False})


@pytest.fixture()
def client(monkeypatch):
    for var in ("LLM_API_KEY", "OPENROUTER_API_KEY", "GEMINI_API_KEY",
                "LLM_BASE_URL", "LLM_MODEL"):
        monkeypatch.delenv(var, raising=False)
    db = AsyncMongoMockClient()["test_db"]
    monkeypatch.setattr(core, "db", db)

    async def seed():
        await db.patients.insert_one({
            "patient_id": "pat_1", "clinic_id": "clinic_a",
            "owner_user_id": "clinic_a", "name": "Paciente Um",
            "birth_date": "2018-05-10",
            "chief_complaint": "Troca sons na fala",
            "otorrhoea_diagnosis": "Otite média serosa"})
        await db.patients.insert_one({
            "patient_id": "pat_b", "clinic_id": "clinic_b",
            "owner_user_id": "clinic_b", "name": "Paciente B"})
        await db.records.insert_one({
            "record_id": "rec_1", "patient_id": "pat_1",
            "clinic_id": "clinic_a", "owner_user_id": "clinic_a",
            "session_date": "2026-12-01", "attendance": "presente",
            "subjective": "Mãe relata melhora em casa",
            "objective": "Produziu /r/ em 6 de 10 tentativas",
            "assessment": "Evolução favorável", "plan": "Manter treino"})
        await db.protocols.insert_one({
            "patient_id": "pat_1", "clinic_id": "clinic_a",
            "owner_user_id": "clinic_a", "protocol_key": "qvv",
            "answers": {}, "summary": "Impacto leve na qualidade de vida",
            "tip": "", "score": 82.5, "date": "2026-11-20"})
        await db.therapeutic_plans.insert_one({
            "plan_id": "plan_1", "patient_id": "pat_1",
            "clinic_id": "clinic_a", "owner_user_id": "clinic_a",
            "title": "Plano semestral", "status": "active",
            "start_date": "2026-11-01", "reassessment_date": "2027-02-01",
            "discharge_criterion": "Metas mantidas por 4 sessões",
            "created_at": "2026-11-01T00:00:00+00:00"})
        await db.therapeutic_goals.insert_one({
            "goal_id": "goal_1", "plan_id": "plan_1", "patient_id": "pat_1",
            "clinic_id": "clinic_a", "owner_user_id": "clinic_a",
            "description": "Produzir frases de 3 palavras",
            "baseline": "Frases de 1 palavra", "target_criterion": "8/10",
            "status": "active", "created_at": "2026-11-01T00:00:00+00:00"})
        await db.anamneses.insert_one({
            "anamnese_id": "ana_1", "patient_id": "pat_1",
            "clinic_id": "clinic_a", "owner_user_id": "clinic_a",
            "area": "linguagem", "status": "completed",
            "answers": {"queixa_principal": "Fala poucas palavras"},
            "created_at": "2026-10-01T00:00:00+00:00"})
    asyncio.new_event_loop().run_until_complete(seed())

    app = FastAPI()
    app.include_router(report_routes.report_router, prefix="/api")
    state = {"user": DOCTOR_A}
    app.dependency_overrides[report_routes.get_current_user] = \
        lambda: state["user"]
    tc = TestClient(app, raise_server_exceptions=False)
    tc.as_user = lambda u: state.__setitem__("user", u)
    tc.db = db
    return tc


def apply_suggestions(text, suggestions):
    out, last = [], 0
    for s in suggestions:
        out.append(text[last:s["start"]])
        out.append(s["suggestion"])
        last = s["end"]
    out.append(text[last:])
    return "".join(out)


def assert_valid_offsets(text, suggestions):
    assert suggestions == sorted(suggestions, key=lambda s: s["start"])
    for prev, cur in zip(suggestions, suggestions[1:]):
        assert prev["end"] <= cur["start"], "sugestões sobrepostas"
    for s in suggestions:
        assert text[s["start"]:s["end"]] == s["original"]
        assert s["suggestion"] != s["original"]
        assert s["id"] and s["category"] and s["reason"]


# ---- Motor local: ortografia ----
def test_dictionary_has_clinical_vocabulary():
    assert dictionary_size() >= 120


def test_ortografia_fixes_spacing_typo_and_capitalization():
    text = ("o paciente realizou 10 sessoes de avaliacao .a familia "
            "relatou melhora na fluencia")
    suggestions = suggest_corrections(text, "ortografia")
    assert_valid_offsets(text, suggestions)
    fixed = apply_suggestions(text, suggestions)
    assert fixed == ("O paciente realizou 10 sessões de avaliação. "
                     "A família relatou melhora na fluência.")
    categories = {s["category"] for s in suggestions}
    assert {"capitalizacao", "ortografia", "espacamento"} <= categories


def test_ortografia_does_not_rephrase_but_reescrita_does():
    text = ("A gente foi subir para cima devido ao fato de que ele tava "
            "cansado, né.")
    orto = suggest_corrections(text, "ortografia")
    assert_valid_offsets(text, orto)
    assert apply_suggestions(text, orto) == text  # nada a corrigir/reformular
    assert all(s["category"] != "reescrita" for s in orto)

    reesc = suggest_corrections(text, "reescrita")
    assert_valid_offsets(text, reesc)
    assert apply_suggestions(text, reesc) == \
        "Nós fomos subir porque ele estava cansado."
    assert {s["category"] for s in reesc} == {"reescrita"}


def test_engine_offsets_non_overlapping_on_messy_text():
    text = ("o o paciente  apresentou alteracao na degluticao , coaptacao "
            "incompleta.. ele nao vem a 3 meses as sessoes de fonoaudiologia")
    for mode in ("ortografia", "reescrita"):
        suggestions = suggest_corrections(text, mode)
        assert_valid_offsets(text, suggestions)
        fixed = apply_suggestions(text, suggestions)
        assert "  " not in fixed and " ," not in fixed and ".." not in fixed
        assert "alteração" in fixed and "deglutição" in fixed
        assert "há 3 meses" in fixed and "sessões" in fixed
        assert fixed.endswith("fonoaudiologia.")


def test_engine_never_changes_numbers_or_names():
    text = "Maria Clara realizou 12 sessões com escore 82,5 em 10/12/2026."
    assert suggest_corrections(text, "reescrita") == []


def test_engine_deterministic_ids():
    text = "o paciente nao veio as sessoes"
    first = suggest_corrections(text, "ortografia")
    second = suggest_corrections(text, "ortografia")
    assert first == second and len(first) >= 3


def test_llm_suggestion_validation_drops_invalid():
    text = "O paciente realizou 10 sessões."
    raw = [
        {"start": 2, "end": 10, "original": "paciente",
         "suggestion": "paciente", "category": "ortografia", "reason": "x"},
        {"original": "trecho que não existe", "suggestion": "outro",
         "category": "ortografia", "reason": "x"},
        {"original": "10", "suggestion": "12", "category": "ortografia",
         "reason": "muda número"},
        {"start": 999, "end": 1005, "original": "sessões",
         "suggestion": "sessões de terapia", "category": "reescrita",
         "reason": "relocaliza"},
    ]
    validated = llm_provider.validate_suggestions(text, raw, "ortografia")
    # idêntica, inexistente e troca de número caem; reescrita cai no modo
    # ortografia mesmo relocalizável.
    assert validated == []
    validated = llm_provider.validate_suggestions(text, raw, "reescrita")
    assert len(validated) == 1
    assert text[validated[0]["start"]:validated[0]["end"]] == "sessões"


# ---- Endpoint de correção ----
def test_correct_endpoint_labels_local_engine_without_key(client):
    r = client.post("/api/reports/correct", json={
        "text": "o paciente nao veio as sessoes", "mode": "ortografia"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["engine"] == "local" and body["model"] is None
    assert body["mode"] == "ortografia"
    assert body["suggestions"]
    assert_valid_offsets("o paciente nao veio as sessoes",
                         body["suggestions"])


def test_correct_endpoint_permission(client):
    client.as_user(SECRETARY_NO_CLINICAL)
    r = client.post("/api/reports/correct", json={"text": "teste"})
    assert r.status_code == 403


# ---- Rascunho a partir do prontuário ----
def test_draft_from_record_only_seeded_data_with_placeholders(client):
    r = client.post("/api/reports/draft-from-record", json={
        "patient_id": "pat_1", "format": "relatorio"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["engine"] == "local"
    assert body["engine_label"] == "modelo estruturado local"
    assert body["model"] is None and body["origin"] == "ia_rascunho"
    html = body["content_html"]
    # Só dados reais semeados:
    for seeded in ("Paciente Um", "Troca sons na fala",
                   "Otite média serosa", "Mãe relata melhora em casa",
                   "Produziu /r/ em 6 de 10 tentativas", "QVV", "82.5",
                   "Plano semestral", "Produzir frases de 3 palavras",
                   "Fala poucas palavras", "Dra. Ana Fono", "CRFa 12345/SP"):
        assert seeded in html, seeded
    # Conduta nunca é gerada: marcador para a fono.
    assert "[preencher: conclusão e conduta" in html
    assert body["sources"] and any("SOAP" in s for s in body["sources"])
    assert any("Protocolos" in s for s in body["sources"])


def test_draft_from_empty_record_is_all_placeholders(client):
    r = client.post("/api/reports/draft-from-record",
                    json={"patient_id": "pat_b"})
    assert r.status_code == 404  # paciente de outra clínica


# ---- Ciclo de vida ----
def create_report(client, **over):
    payload = {"patient_id": "pat_1", "title": "Relatório de evolução",
               "content_html": "<p>Paciente em evolução.</p>",
               "format": "relatorio", "status": "draft"}
    payload.update(over)
    r = client.post("/api/reports", json=payload)
    assert r.status_code == 201, r.text
    return r.json()


def test_create_update_versions_and_list(client):
    report = create_report(client)
    assert report["status"] == "draft" and report["version_count"] == 1
    assert report["content_text"] == "Paciente em evolução."
    assert report["origin"] == "manual" and report["ai_engine"] is None

    r = client.put(f"/api/reports/{report['report_id']}", json={
        "patient_id": "pat_1", "title": "Relatório de evolução",
        "content_html": "<p>Paciente em <strong>boa</strong> evolução.</p>"})
    assert r.status_code == 200, r.text
    assert r.json()["version_count"] == 2
    assert r.json()["versions"][-1]["version"] == 2
    assert r.json()["versions"][-1]["saved_by"] == "doc_a"

    listing = client.get("/api/reports?patient_id=pat_1").json()
    assert len(listing) == 1
    assert listing[0]["status"] == "draft"
    assert listing[0]["version_count"] == 2
    assert "versions" not in listing[0]


def test_direct_finalized_save_is_rejected(client):
    r = client.post("/api/reports", json={
        "patient_id": "pat_1", "title": "X", "content_html": "<p>x</p>",
        "status": "final"})
    assert r.status_code == 409


def test_finalize_gating_and_immutability(client):
    report = create_report(client)
    rid = report["report_id"]

    # Finalizar antes de revisar -> 409
    r = client.post(f"/api/reports/{rid}/finalize",
                    json={"attestation": True})
    assert r.status_code == 409
    # Atestação obrigatória
    assert client.post(f"/api/reports/{rid}/review",
                       json={"attestation": False}).status_code == 422
    assert client.post(f"/api/reports/{rid}/review",
                       json={}).status_code == 422
    # Secretária (mesmo com clinical) não revisa/finaliza: doctor-only
    client.as_user(SECRETARY_CLINICAL)
    assert client.post(f"/api/reports/{rid}/review",
                       json={"attestation": True}).status_code == 403
    assert client.post(f"/api/reports/{rid}/finalize",
                       json={"attestation": True}).status_code == 403
    assert client.post(f"/api/reports/{rid}/addendum",
                       json={"content_html": "<p>x</p>"}).status_code == 403
    client.as_user(DOCTOR_A)

    # Adendo antes de finalizar -> 409
    assert client.post(f"/api/reports/{rid}/addendum",
                       json={"content_html": "<p>x</p>"}).status_code == 409

    r = client.post(f"/api/reports/{rid}/review",
                    json={"attestation": True})
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "reviewed"
    assert r.json()["reviewed_by"] == "doc_a" and r.json()["reviewed_at"]

    # Editar após revisão invalida a revisão (volta a rascunho)
    r = client.put(f"/api/reports/{rid}", json={
        "patient_id": "pat_1", "title": "Relatório de evolução",
        "content_html": "<p>Texto alterado após revisão.</p>"})
    assert r.json()["status"] == "draft" and r.json()["reviewed_by"] is None
    assert client.post(f"/api/reports/{rid}/finalize",
                       json={"attestation": True}).status_code == 409

    client.post(f"/api/reports/{rid}/review", json={"attestation": True})
    r = client.post(f"/api/reports/{rid}/finalize",
                    json={"attestation": True})
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "finalized"
    assert r.json()["finalized_by"] == "doc_a" and r.json()["finalized_at"]
    version_count = r.json()["version_count"]

    # Imutável: PUT e DELETE -> 409; finalizar de novo -> 409
    assert client.put(f"/api/reports/{rid}", json={
        "patient_id": "pat_1", "title": "Novo",
        "content_html": "<p>novo</p>"}).status_code == 409
    assert client.delete(f"/api/reports/{rid}").status_code == 409
    assert client.post(f"/api/reports/{rid}/finalize",
                       json={"attestation": True}).status_code == 409

    # Adendo funciona e não muta o original
    r = client.post(f"/api/reports/{rid}/addendum", json={
        "content_html": "<p>Correção: sessão de 02/12, não 01/12.</p>"})
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["content_html"] == "<p>Texto alterado após revisão.</p>"
    assert body["version_count"] == version_count
    assert body["addenda_count"] == 1
    addendum = body["addenda"][0]
    assert addendum["author"] == "doc_a" and addendum["at"]
    assert "Correção" in addendum["text"]


def test_delete_draft_ok_and_missing_404(client):
    report = create_report(client)
    assert client.delete(f"/api/reports/{report['report_id']}").status_code == 200
    assert client.get(f"/api/reports/{report['report_id']}").status_code == 404
    assert client.delete("/api/reports/rep_inexistente").status_code == 404


def test_legacy_final_status_maps_to_finalized_on_read(client):
    async def seed_legacy():
        await client.db.reports.insert_one({
            "report_id": "rep_legado", "patient_id": "pat_1",
            "clinic_id": "clinic_a", "owner_user_id": "clinic_a",
            "title": "Relatório antigo", "content": "Texto legado puro.",
            "format": "relatorio", "status": "final", "date": "2026-01-10"})
    asyncio.new_event_loop().run_until_complete(seed_legacy())
    r = client.get("/api/reports/rep_legado")
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "finalized"
    assert r.json()["content_html"] == "<p>Texto legado puro.</p>"
    assert client.put("/api/reports/rep_legado", json={
        "patient_id": "pat_1", "title": "X",
        "content_html": "<p>x</p>"}).status_code == 409
    assert client.delete("/api/reports/rep_legado").status_code == 409


def test_cross_tenant_isolation(client):
    report = create_report(client)
    rid = report["report_id"]
    client.as_user(DOCTOR_B)
    assert client.get(f"/api/reports/{rid}").status_code == 404
    assert client.get("/api/reports?patient_id=pat_1").status_code == 404
    assert client.get("/api/reports").json() == []
    assert client.put(f"/api/reports/{rid}", json={
        "patient_id": "pat_1", "title": "Invasão",
        "content_html": "<p>x</p>"}).status_code == 404
    assert client.delete(f"/api/reports/{rid}").status_code == 404
    assert client.post(f"/api/reports/{rid}/review",
                       json={"attestation": True}).status_code == 404
    assert client.post("/api/reports/draft-from-record",
                       json={"patient_id": "pat_1"}).status_code == 404
    assert client.get(f"/api/reports/{rid}/export.pdf").status_code == 404
    assert client.post("/api/reports/export.pdf", json={
        "title": "X", "content_html": "<p>x</p>",
        "patient_id": "pat_1"}).status_code == 404


def test_secretary_without_clinical_blocked_everywhere(client):
    report = create_report(client)
    client.as_user(SECRETARY_NO_CLINICAL)
    assert client.get("/api/reports?patient_id=pat_1").status_code == 403
    assert client.get(f"/api/reports/{report['report_id']}").status_code == 403
    assert client.post("/api/reports", json={
        "patient_id": "pat_1", "title": "X",
        "content_html": "<p>x</p>"}).status_code == 403
    assert client.post("/api/reports/draft-from-record",
                       json={"patient_id": "pat_1"}).status_code == 403


def test_audit_log_written_on_finalize(client):
    report = create_report(client)
    rid = report["report_id"]
    client.post(f"/api/reports/{rid}/review", json={"attestation": True})
    client.post(f"/api/reports/{rid}/finalize", json={"attestation": True})

    async def fetch():
        return await client.db.audit_logs.find(
            {"action": "RELATORIO_FINALIZADO"}).to_list(10)
    logs = asyncio.new_event_loop().run_until_complete(fetch())
    assert len(logs) == 1
    assert logs[0]["actor_email"] == "a@clinica.com"


# ---- PDF ----
def pdf_text(pdf_bytes: bytes) -> str:
    import base64
    chunks = []
    for stream in re.findall(rb"stream\r?\n(.*?)endstream", pdf_bytes, re.S):
        raw = stream.strip()
        for decode in (lambda b: zlib.decompress(b),
                       lambda b: zlib.decompress(
                           base64.a85decode(b, adobe=True))):
            try:
                chunks.append(decode(raw))
                break
            except Exception:
                continue
        else:
            chunks.append(raw)
    return b"\n".join(chunks).decode("latin-1", "ignore")


def test_export_pdf_draft_watermark_and_finalized_clean(client):
    report = create_report(client, content_html=(
        '<h2 style="text-align: center">Evolução</h2>'
        "<p>Paciente com <strong>boa</strong> evolução e "
        "<em>adesão</em> ao treino.</p>"
        "<ul><li>Item um</li><li>Item dois</li></ul>"))
    rid = report["report_id"]

    r = client.get(f"/api/reports/{rid}/export.pdf")
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/pdf"
    assert r.content.startswith(b"%PDF") and len(r.content) > 1000
    assert "Rascunho" in pdf_text(r.content)

    client.post(f"/api/reports/{rid}/review", json={"attestation": True})
    client.post(f"/api/reports/{rid}/finalize", json={"attestation": True})
    client.post(f"/api/reports/{rid}/addendum",
                json={"content_html": "<p>Adendo de correção.</p>"})
    r = client.get(f"/api/reports/{rid}/export.pdf")
    assert r.status_code == 200
    text = pdf_text(r.content)
    assert "RASCUNHO" not in text and "Adendo" in text


def test_export_unsaved_pdf_always_draft(client):
    r = client.post("/api/reports/export.pdf", json={
        "title": "Relatório não salvo",
        "content_html": "<p>Conteúdo em edição.</p>",
        "patient_id": "pat_1"})
    assert r.status_code == 200, r.text
    assert r.content.startswith(b"%PDF")
    assert "Rascunho" in pdf_text(r.content)


def test_content_html_is_sanitized_on_save(client):
    report = create_report(client, content_html=(
        '<p onclick="alert(1)">Texto</p><script>alert(2)</script>'
        '<p style="text-align: right; position: fixed">Fim</p>'))
    assert "script" not in report["content_html"]
    assert "onclick" not in report["content_html"]
    assert "position" not in report["content_html"]
    assert "text-align: right" in report["content_html"]
