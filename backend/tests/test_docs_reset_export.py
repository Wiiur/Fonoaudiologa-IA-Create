"""Workstream D: documentos CFFa 645, reset de senha e exportação JSON."""
import asyncio
import json
import os
import sys
from datetime import datetime, timezone, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("APP_ENV", "production")
# Garante SMTP desligado por padrão nestes testes.
for _k in ("SMTP_HOST", "SMTP_FROM", "SMTP_USERNAME", "SMTP_PASSWORD"):
    os.environ.pop(_k, None)

import pytest
from fastapi import HTTPException
from mongomock_motor import AsyncMongoMockClient

import core
import docs_routes
from core import User, hash_password, verify_password, hash_token
from clinical_documents import (
    build_document_sections, sections_to_text, sections_to_html,
    sections_to_pdf, validate_document_request, SIGNATURE_NOTICE,
)
from docs_routes import (
    ClinicalDocumentCreate, DeliveryRecord, PasswordResetRequest,
    PasswordResetConfirm, create_clinical_document, record_document_delivery,
    request_password_reset, confirm_password_reset, export_patient,
    export_clinic, sanitize_for_export,
)


@pytest.fixture(autouse=True)
def fake_db(monkeypatch):
    db = AsyncMongoMockClient()["test_db"]
    monkeypatch.setattr(core, "db", db)
    return db


def run(coro):
    return asyncio.get_event_loop_policy().new_event_loop().run_until_complete(coro)


DOCTOR = User(user_id="doc1", email="fono@clinica.com", name="Dra. Ana",
              role="doctor", clinic_id="doc1",
              professional_name="Ana Souza", crfa_number="12345", crfa_state="SP")
OTHER_DOCTOR = User(user_id="doc2", email="outra@clinica.com", name="Dr. Bia",
                    role="doctor", clinic_id="doc2")


async def seed_patient(db, clinic="doc1", pid="pat1", name="Paciente Um"):
    await db.patients.insert_one({
        "patient_id": pid, "clinic_id": clinic, "owner_user_id": clinic,
        "name": name, "birth_date": "2015-03-02",
        "otorrhoea_diagnosis": "NAO_DEVE_VAZAR_PARA_DOCUMENTO"})
    await db.records.insert_one({
        "patient_id": pid, "clinic_id": clinic, "owner_user_id": clinic,
        "session_date": "2026-12-01", "attendance": "presente",
        "subjective": "s", "objective": "o", "assessment": "a", "plan": "p"})
    await db.records.insert_one({
        "patient_id": pid, "clinic_id": clinic, "owner_user_id": clinic,
        "session_date": "2026-12-08", "attendance": "falta",
        "absence_reason": "doente"})


# ---------------- Documentos CFFa 645 ----------------
def test_document_requires_recipient_and_purpose():
    with pytest.raises(ValueError):
        validate_document_request({"document_type": "declaracao",
                                   "recipient": "", "purpose": "x"})
    with pytest.raises(ValueError):
        validate_document_request({"document_type": "declaracao",
                                   "recipient": "Escola", "purpose": " "})
    with pytest.raises(ValueError):
        validate_document_request({"document_type": "receita",
                                   "recipient": "Escola", "purpose": "x"})


def test_cid_cif_only_with_explicit_consent():
    base = {"document_type": "relatorio", "recipient": "Escola",
            "purpose": "acompanhamento", "cid": "F80.0"}
    with pytest.raises(ValueError, match="consentimento"):
        validate_document_request(base)
    validate_document_request({**base, "include_codes_consent": True})


def test_parecer_and_laudo_require_clinician_text():
    for t in ("parecer", "laudo"):
        with pytest.raises(ValueError):
            validate_document_request({"document_type": t, "recipient": "Médico",
                                       "purpose": "avaliação", "body": ""})
    with pytest.raises(ValueError):
        validate_document_request({"document_type": "atestado",
                                   "recipient": "Escola", "purpose": "falta"})


def test_document_sections_signature_placeholder_and_no_auto_cid(fake_db):
    run(seed_patient(fake_db))

    async def gen():
        return await create_clinical_document(ClinicalDocumentCreate(
            patient_id="pat1", document_type="declaracao",
            recipient="Escola Municipal", purpose="justificar ausência",
            city="Nova Odessa"), user=DOCTOR)
    doc = run(gen())
    text = doc["content_text"]
    assert "Escola Municipal" in text and "justificar ausência" in text
    assert "Paciente Um" in text and "CRFa 12345/SP" in text
    assert "2" in text and "falta" in text  # contagem real das evoluções
    assert SIGNATURE_NOTICE in text
    assert "____" in text  # espaço de assinatura em branco
    assert doc["signature_status"] == "unsigned_placeholder"
    # Diagnóstico do prontuário NUNCA é copiado automaticamente.
    assert "NAO_DEVE_VAZAR_PARA_DOCUMENTO" not in text
    assert doc["cid"] is None and doc["deliveries"] == []


def test_document_with_consented_cid_and_delivery_recorded(fake_db):
    run(seed_patient(fake_db))

    async def flow():
        doc = await create_clinical_document(ClinicalDocumentCreate(
            patient_id="pat1", document_type="relatorio",
            recipient="Operadora", purpose="continuidade do tratamento",
            body="Síntese clínica escrita pela fonoaudióloga.",
            cid="F80.0", cif="b320", include_codes_consent=True), user=DOCTOR)
        assert "CID: F80.0" in doc["content_text"]
        assert "CIF: b320" in doc["content_text"]
        assert "Síntese clínica escrita" in doc["content_text"]
        result = await record_document_delivery(
            doc["document_id"],
            DeliveryRecord(channel="email", recipient_name="Operadora X"),
            user=DOCTOR)
        return doc, result
    doc, result = run(flow())
    assert result["deliveries"][0]["channel"] == "email"
    assert result["deliveries"][0]["recipient_name"] == "Operadora X"
    assert result["deliveries"][0]["delivered_at"]

    async def audit_actions():
        logs = await fake_db.audit_logs.find({}).to_list(50)
        return [l["action"] for l in logs]
    actions = run(audit_actions())
    assert "GEROU_DOCUMENTO_CFFA" in actions
    assert "ENTREGOU_DOCUMENTO_CFFA" in actions


def test_document_cross_clinic_and_secretary_blocked(fake_db):
    run(seed_patient(fake_db))
    with pytest.raises(HTTPException) as e:
        run(create_clinical_document(ClinicalDocumentCreate(
            patient_id="pat1", document_type="declaracao",
            recipient="Escola", purpose="x"), user=OTHER_DOCTOR))
    assert e.value.status_code == 404
    secretary = User(user_id="sec1", email="s@a.com", name="Sec",
                     role="secretary", clinic_id="doc1")
    with pytest.raises(HTTPException) as e:
        run(create_clinical_document(ClinicalDocumentCreate(
            patient_id="pat1", document_type="declaracao",
            recipient="Escola", purpose="x"), user=secretary))
    assert e.value.status_code == 403


def test_document_html_escapes_and_pdf_builds():
    sections = build_document_sections(
        {"document_type": "parecer", "recipient": "<script>alert(1)</script>",
         "purpose": "responder quesito", "body": "Texto <b>clínico</b>."},
        {"name": "Paciente <Um>"}, {"name": "Ana", "crfa_number": "1",
                                     "crfa_state": "SP"},
        [], [], [], [])
    html_out = sections_to_html(sections, "Parecer")
    assert "<script>" not in html_out and "&lt;script&gt;" in html_out
    assert sections_to_pdf(sections).startswith(b"%PDF")
    assert "Parecer" in sections_to_text(sections)


def test_atestado_rest_days_from_clinician_fields(fake_db):
    run(seed_patient(fake_db))
    doc = run(create_clinical_document(ClinicalDocumentCreate(
        patient_id="pat1", document_type="atestado", recipient="Escola",
        purpose="afastamento", reason="repouso vocal orientado",
        rest_days=3, start_date="2026-12-15"), user=DOCTOR))
    assert "3 dia(s)" in doc["content_text"]
    assert "15/12/2026" in doc["content_text"]
    assert "repouso vocal orientado" in doc["content_text"]


# ---------------- Recuperação de senha ----------------
class FakeRequest:
    class client:
        host = "127.0.0.1"


async def seed_account(db):
    await db.users.insert_one({
        "user_id": "doc1", "email": "fono@clinica.com", "name": "Ana",
        "role": "doctor", "clinic_id": "doc1", "status": "active",
        "password_hash": hash_password("senha-antiga-1")})
    await db.user_sessions.insert_one({
        "user_id": "doc1", "session_token_hash": hash_token("sessao-antiga"),
        "expires_at": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()})


def test_reset_without_smtp_is_honest_and_token_still_hashed(fake_db, monkeypatch):
    run(seed_account(fake_db))
    monkeypatch.setattr(docs_routes, "smtp_config", lambda: None)
    result = run(request_password_reset(
        PasswordResetRequest(email="fono@clinica.com"), FakeRequest()))
    assert result["email_delivery"] == "not_configured"
    assert "nenhum link foi enviado" in result["message"]

    async def stored():
        return await fake_db.password_reset_tokens.find({}).to_list(10)
    tokens = run(stored())
    assert len(tokens) == 1
    # Só o hash é guardado; o token cru não aparece em nenhum campo.
    assert len(tokens[0]["token_hash"]) == 64
    assert tokens[0]["used_at"] is None


def test_reset_unknown_email_generic_response(fake_db, monkeypatch):
    monkeypatch.setattr(docs_routes, "smtp_config",
                        lambda: {"host": "smtp.x", "from": "a@b.com"})
    result = run(request_password_reset(
        PasswordResetRequest(email="ninguem@exemplo.com"), FakeRequest()))
    assert result["ok"] is True
    assert "Se houver uma conta" in result["message"]


def test_reset_token_lifecycle_single_use_and_session_revocation(fake_db, monkeypatch):
    run(seed_account(fake_db))
    sent = {}

    async def fake_send(to, subject, body):
        sent["to"], sent["body"] = to, body
        return {"status": "sent", "detail": "ok"}
    monkeypatch.setattr(docs_routes, "send_email", fake_send)
    monkeypatch.setattr(docs_routes, "smtp_config",
                        lambda: {"host": "smtp.x", "from": "a@b.com"})
    result = run(request_password_reset(
        PasswordResetRequest(email="fono@clinica.com"), FakeRequest()))
    assert result["email_delivery"] == "configured"
    token = sent["body"].split("token=")[1].split()[0].strip()

    # Token errado não troca a senha.
    with pytest.raises(HTTPException):
        run(confirm_password_reset(PasswordResetConfirm(
            token="token-errado", new_password="nova-senha-123")))
    # Senha curta é recusada sem consumir o token.
    with pytest.raises(HTTPException):
        run(confirm_password_reset(PasswordResetConfirm(
            token=token, new_password="curta")))
    ok = run(confirm_password_reset(PasswordResetConfirm(
        token=token, new_password="nova-senha-123")))
    assert ok["ok"] is True
    # Uso único: segunda tentativa falha.
    with pytest.raises(HTTPException):
        run(confirm_password_reset(PasswordResetConfirm(
            token=token, new_password="outra-senha-456")))

    async def check():
        user = await fake_db.users.find_one({"user_id": "doc1"})
        sessions = await fake_db.user_sessions.find({"user_id": "doc1"}).to_list(10)
        return user, sessions
    user, sessions = run(check())
    assert verify_password("nova-senha-123", user["password_hash"])
    assert not verify_password("senha-antiga-1", user["password_hash"])
    assert sessions == []  # sessões revogadas


def test_reset_expired_token_rejected(fake_db):
    run(seed_account(fake_db))

    async def seed_expired():
        await fake_db.password_reset_tokens.insert_one({
            "token_hash": hash_token("token-expirado"),
            "account_collection": "users", "account_id": "doc1",
            "email": "fono@clinica.com",
            "expires_at": (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat(),
            "used_at": None})
    run(seed_expired())
    with pytest.raises(HTTPException) as e:
        run(confirm_password_reset(PasswordResetConfirm(
            token="token-expirado", new_password="nova-senha-123")))
    assert e.value.status_code == 400


def test_reset_new_request_supersedes_previous(fake_db, monkeypatch):
    run(seed_account(fake_db))
    bodies = []

    async def fake_send(to, subject, body):
        bodies.append(body)
        return {"status": "sent", "detail": "ok"}
    monkeypatch.setattr(docs_routes, "send_email", fake_send)
    monkeypatch.setattr(docs_routes, "smtp_config",
                        lambda: {"host": "smtp.x", "from": "a@b.com"})
    run(request_password_reset(
        PasswordResetRequest(email="fono@clinica.com"), FakeRequest()))
    run(request_password_reset(
        PasswordResetRequest(email="fono@clinica.com"), FakeRequest()))
    first = bodies[0].split("token=")[1].split()[0].strip()
    second = bodies[1].split("token=")[1].split()[0].strip()
    assert first != second
    with pytest.raises(HTTPException):
        run(confirm_password_reset(PasswordResetConfirm(
            token=first, new_password="nova-senha-123")))
    assert run(confirm_password_reset(PasswordResetConfirm(
        token=second, new_password="nova-senha-123")))["ok"] is True


def test_send_email_not_configured_never_claims_sent(monkeypatch):
    monkeypatch.setattr(docs_routes, "smtp_config", lambda: None)
    result = run(docs_routes.send_email("a@b.com", "oi", "corpo"))
    assert result["status"] == "not_configured"


# ---------------- Exportação JSON ----------------
def test_sanitize_strips_secrets_recursively():
    dirty = {"name": "Ana", "password_hash": "x", "nested": {
        "session_token": "y", "asaas_api_key": "z", "ok": 1},
        "list": [{"token": "t", "value": 2}]}
    clean = sanitize_for_export(dirty)
    assert clean == {"name": "Ana", "nested": {"ok": 1},
                     "list": [{"value": 2}]}


def test_patient_export_scoped_and_audited(fake_db):
    async def seed():
        await seed_patient(fake_db)
        await seed_patient(fake_db, clinic="doc2", pid="pat2", name="Outra Clínica")
        await fake_db.attachments.insert_one({
            "patient_id": "pat1", "clinic_id": "doc1", "owner_user_id": "doc1",
            "filename": "exame.pdf", "file_path": "uploads/doc1/pat1/exame.pdf",
            "storage_key": "segredo-interno"})
    run(seed())
    response = run(export_patient("pat1", user=DOCTOR))
    payload = json.loads(response.body)
    assert payload["export_type"] == "patient"
    assert payload["data"]["patient"]["name"] == "Paciente Um"
    assert len(payload["data"]["records"]) == 2
    assert payload["data"]["attachments"][0]["filename"] == "exame.pdf"
    assert "file_path" not in payload["data"]["attachments"][0]
    assert "storage_key" not in payload["data"]["attachments"][0]
    assert "Outra Clínica" not in response.body.decode()

    async def audit_actions():
        logs = await fake_db.audit_logs.find({}).to_list(50)
        return [l["action"] for l in logs]
    assert "EXPORTOU_PRONTUARIO" in run(audit_actions())

    # Outra clínica não exporta este paciente.
    with pytest.raises(HTTPException) as e:
        run(export_patient("pat1", user=OTHER_DOCTOR))
    assert e.value.status_code == 404


def test_clinic_export_only_own_tenant_and_no_secrets(fake_db):
    async def seed():
        await seed_patient(fake_db)
        await seed_patient(fake_db, clinic="doc2", pid="pat2", name="Outra Clínica")
        await fake_db.users.insert_one({
            "user_id": "doc1", "email": "fono@clinica.com", "name": "Ana",
            "role": "doctor", "clinic_id": "doc1",
            "password_hash": "hash-secreto"})
        await fake_db.users.insert_one({
            "user_id": "doc2", "email": "outra@clinica.com", "name": "Bia",
            "role": "doctor", "clinic_id": "doc2",
            "password_hash": "outro-hash"})
        await fake_db.team.insert_one({
            "id": "sec1", "clinic_id": "doc1", "owner_user_id": "doc1",
            "email": "sec@clinica.com", "name": "Sec", "status": "Ativo",
            "password_hash": "hash-equipe", "invite_token": "convite-secreto"})
    run(seed())
    response = run(export_clinic(user=DOCTOR))
    body = response.body.decode()
    payload = json.loads(body)
    assert payload["export_type"] == "clinic"
    assert [p["name"] for p in payload["data"]["patients"]] == ["Paciente Um"]
    assert "Outra Clínica" not in body
    assert "hash-secreto" not in body and "convite-secreto" not in body
    assert payload["counts"]["patients"] == 1
    assert payload["counts"]["records"] == 2

    async def audit_actions():
        logs = await fake_db.audit_logs.find({}).to_list(50)
        return [l["action"] for l in logs]
    assert "EXPORTOU_CLINICA" in run(audit_actions())
