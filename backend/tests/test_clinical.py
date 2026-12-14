"""Workstream C tests: consents (P0.2), therapeutic plan (P0.6), anamnese (P0.7).

In-process FastAPI TestClient over clinical_router only, with mongomock-motor
and dependency-overridden auth (same fake-db pattern as test_security_tenancy).
"""
import asyncio
import hashlib
import os
import sys
from datetime import date, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("APP_ENV", "production")

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from mongomock_motor import AsyncMongoMockClient

import core
import clinical_routes
from core import User

DOCTOR_A = User(user_id="doc_a", email="a@clinica.com", name="Dra. A",
                role="doctor", clinic_id="clinic_a")
DOCTOR_B = User(user_id="doc_b", email="b@clinica.com", name="Dr. B",
                role="doctor", clinic_id="clinic_b")
SECRETARY_A = User(user_id="sec_a", email="sec@clinica.com", name="Sec",
                   role="secretary", clinic_id="clinic_a")
PATIENT_USER = User(user_id="user_pat1", email="paciente@mail.com", name="Paciente Um",
                    role="patient", clinic_id="clinic_a", patient_id="pat_1")


@pytest.fixture()
def client(monkeypatch):
    db = AsyncMongoMockClient()["test_db"]
    monkeypatch.setattr(core, "db", db)

    async def seed():
        await db.patients.insert_one({
            "patient_id": "pat_1", "clinic_id": "clinic_a", "owner_user_id": "clinic_a",
            "linked_user_id": "user_pat1", "name": "Paciente Um"})
        await db.patients.insert_one({
            "patient_id": "pat_2", "clinic_id": "clinic_a", "owner_user_id": "clinic_a",
            "linked_user_id": "user_pat2", "name": "Paciente Dois"})
        await db.patients.insert_one({
            "patient_id": "pat_b", "clinic_id": "clinic_b", "owner_user_id": "clinic_b",
            "name": "Paciente B"})
    asyncio.new_event_loop().run_until_complete(seed())

    app = FastAPI()
    app.include_router(clinical_routes.clinical_router, prefix="/api")
    state = {"user": DOCTOR_A}
    app.dependency_overrides[clinical_routes.get_current_user] = lambda: state["user"]
    tc = TestClient(app, raise_server_exceptions=False)
    tc.as_user = lambda u: state.__setitem__("user", u)
    tc.db = db
    return tc


def accept_payload(**over):
    payload = {"consent_type": "tele_tcle", "accepted_by_role": "patient",
               "accepted_by_name": "Paciente Um", "acknowledged": True}
    payload.update(over)
    return payload


# ---- Consent templates ----
def test_consent_templates_are_versioned_minutas_with_hash(client):
    r = client.get("/api/consents/templates")
    assert r.status_code == 200
    templates = r.json()
    assert {t["consent_type"] for t in templates} == {
        "tele_tcle", "lgpd_sensitive", "recording",
        "sharing_school_team", "guardian_minor"}
    for t in templates:
        assert t["is_draft_minuta"] is True
        assert "MINUTA — revisar com advogado/DPO antes do uso real" in t["body"]
        assert t["version"] == clinical_routes.CONSENT_TEMPLATE_VERSION
        assert t["text_hash"] == hashlib.sha256(t["body"].encode("utf-8")).hexdigest()


def test_patient_accepts_consent_with_evidence(client):
    client.as_user(PATIENT_USER)
    r = client.post("/api/patients/pat_1/consents", json=accept_payload(),
                    headers={"User-Agent": "TestBrowser/1.0",
                             "X-Forwarded-For": "203.0.113.7, 10.0.0.1"})
    assert r.status_code == 201, r.text
    doc = r.json()
    assert doc["status"] == "active"
    assert doc["accepted_by_role"] == "patient"
    assert doc["accepted_by_name"] == "Paciente Um"
    assert doc["channel"] == "portal"
    assert doc["ip_address"] == "203.0.113.7"
    assert doc["user_agent"] == "TestBrowser/1.0"
    assert doc["accepted_at"]
    assert doc["template_version"] == clinical_routes.CONSENT_TEMPLATE_VERSION
    assert len(doc["text_hash"]) == 64

    listing = client.get("/api/patients/pat_1/consents").json()
    assert listing["summary"]["tele_tcle"]["status"] == "active"
    assert listing["summary"]["recording"]["status"] == "never_accepted"
    assert len(listing["consents"]) == 1


def test_doctor_registers_in_person_guardian_consent(client):
    r = client.post("/api/patients/pat_1/consents", json=accept_payload(
        consent_type="guardian_minor", accepted_by_role="guardian",
        accepted_by_name="Mãe do Paciente", relationship="mãe"))
    assert r.status_code == 201, r.text
    assert r.json()["channel"] == "presencial_registrado_pelo_profissional"
    assert r.json()["relationship"] == "mãe"


@pytest.mark.parametrize("over", [
    {"acknowledged": False},
    {"consent_type": "guardian_minor"},  # paciente não assina termo do responsável
    {"accepted_by_role": "guardian"},  # responsável sem parentesco
    {"consent_type": "sharing_school_team"},  # compartilhamento sem escopo
    {"accepted_by_name": "  "},
])
def test_consent_acceptance_validation(client, over):
    r = client.post("/api/patients/pat_1/consents", json=accept_payload(**over))
    assert r.status_code == 422, r.text


def test_sharing_consent_with_scope_and_stale_version_conflict(client):
    r = client.post("/api/patients/pat_1/consents", json=accept_payload(
        consent_type="sharing_school_team",
        scope_notes="Escola Municipal X — relatório de evolução semestral"))
    assert r.status_code == 201, r.text
    stale = client.post("/api/patients/pat_1/consents",
                        json=accept_payload(template_version="1900-01-01.1"))
    assert stale.status_code == 409


def test_consent_revocation_and_reacceptance(client):
    client.as_user(PATIENT_USER)
    consent_id = client.post("/api/patients/pat_1/consents",
                             json=accept_payload(consent_type="recording")).json()["consent_id"]
    r = client.post(f"/api/patients/pat_1/consents/{consent_id}/revoke",
                    json={"reason": "Não quero mais gravações."})
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "revoked"
    assert r.json()["revoked_at"] and r.json()["revocation_reason"]
    again = client.post(f"/api/patients/pat_1/consents/{consent_id}/revoke", json={})
    assert again.status_code == 409
    listing = client.get("/api/patients/pat_1/consents").json()
    assert listing["summary"]["recording"]["status"] == "revoked"
    # Re-aceitar depois de revogar cria novo registro ativo (histórico preservado).
    client.post("/api/patients/pat_1/consents", json=accept_payload(consent_type="recording"))
    listing = client.get("/api/patients/pat_1/consents").json()
    assert listing["summary"]["recording"]["status"] == "active"
    assert len([c for c in listing["consents"] if c["consent_type"] == "recording"]) == 2


def test_consent_tenant_and_role_isolation(client):
    client.as_user(DOCTOR_B)
    assert client.get("/api/patients/pat_1/consents").status_code == 404
    assert client.post("/api/patients/pat_1/consents",
                       json=accept_payload()).status_code == 404
    client.as_user(PATIENT_USER)
    assert client.get("/api/patients/pat_2/consents").status_code == 404
    client.as_user(SECRETARY_A)
    assert client.get("/api/patients/pat_1/consents").status_code == 200
    assert client.post("/api/patients/pat_1/consents",
                       json=accept_payload()).status_code == 403


# ---- Therapeutic plan ----
def make_plan(client, **over):
    payload = {"patient_id": "pat_1", "title": "Plano 2027",
               "start_date": "2026-12-14",
               "reassessment_date": (date.today() + timedelta(days=90)).isoformat(),
               "discharge_criterion": "Objetivos de longo prazo atingidos e mantidos por 4 sessões."}
    payload.update(over)
    r = client.post("/api/therapeutic-plans", json=payload)
    assert r.status_code == 201, r.text
    return r.json()


def test_plan_with_measurable_goals(client):
    plan = make_plan(client)
    assert plan["reassessment_overdue"] is False
    assert plan["goals"] == []
    r = client.post(f"/api/therapeutic-plans/{plan['plan_id']}/goals", json={
        "description": "Produzir frases de 3 palavras em brincadeira dirigida",
        "term": "short", "baseline": "Frases de 1–2 palavras em 2/10 oportunidades",
        "target_criterion": "Frases de 3 palavras em 8/10 oportunidades, sem modelo",
        "deadline": (date.today() + timedelta(days=60)).isoformat()})
    assert r.status_code == 201, r.text
    goal = r.json()
    r2 = client.post(f"/api/therapeutic-plans/{plan['plan_id']}/goals", json={
        "description": "Narrar eventos do dia com sequência lógica", "term": "long"})
    assert r2.status_code == 201

    plans = client.get("/api/patients/pat_1/therapeutic-plans").json()
    assert len(plans) == 1 and len(plans[0]["goals"]) == 2
    assert plans[0]["goals"][0]["baseline"]
    assert plans[0]["goals"][0]["deadline_overdue"] is False

    done = client.patch(
        f"/api/therapeutic-plans/{plan['plan_id']}/goals/{goal['goal_id']}",
        json={"status": "achieved", "progress_notes": "Atingido em sessão."})
    assert done.status_code == 200 and done.json()["achieved_at"]


def test_plan_reassessment_and_goal_deadline_overdue_flags(client):
    past = (date.today() - timedelta(days=10)).isoformat()
    plan = make_plan(client, start_date="2026-01-01", reassessment_date=past)
    assert plan["reassessment_overdue"] is True
    assert plan["reassessment_days_overdue"] == 10
    client.post(f"/api/therapeutic-plans/{plan['plan_id']}/goals", json={
        "description": "Objetivo vencido", "deadline": past})
    listed = client.get("/api/patients/pat_1/therapeutic-plans").json()[0]
    assert listed["reassessment_overdue"] is True
    assert listed["goals"][0]["deadline_overdue"] is True
    # Plano encerrado não fica "vencido".
    client.patch(f"/api/therapeutic-plans/{plan['plan_id']}", json={"status": "completed"})
    listed = client.get("/api/patients/pat_1/therapeutic-plans").json()[0]
    assert listed["reassessment_overdue"] is False


def test_plan_validation_and_isolation(client):
    bad = client.post("/api/therapeutic-plans", json={
        "patient_id": "pat_1", "start_date": "2026-12-14",
        "reassessment_date": "2026-12-01"})
    assert bad.status_code == 422
    plan = make_plan(client)
    client.as_user(PATIENT_USER)
    assert client.get("/api/patients/pat_1/therapeutic-plans").status_code == 200
    assert client.post("/api/therapeutic-plans",
                       json={"patient_id": "pat_1"}).status_code == 403
    client.as_user(DOCTOR_B)
    assert client.get("/api/patients/pat_1/therapeutic-plans").status_code == 404
    assert client.patch(f"/api/therapeutic-plans/{plan['plan_id']}",
                        json={"title": "x"}).status_code == 404
    assert client.post(f"/api/therapeutic-plans/{plan['plan_id']}/goals",
                       json={"description": "invasão"}).status_code == 404


# ---- Anamnese ----
def test_anamnese_templates_six_areas_structured(client):
    r = client.get("/api/anamnese/templates")
    assert r.status_code == 200
    templates = r.json()
    assert {t["area"] for t in templates} == {
        "voz", "linguagem", "motricidade_orofacial",
        "disfagia", "fluencia", "audiologia"}
    for t in templates:
        assert t["version"] == clinical_routes.ANAMNESE_TEMPLATE_VERSION
        assert len(t["fields"]) >= 10
        assert any(f["required"] for f in t["fields"])
        assert "protocolos licenciados" in t["notice"]


def test_anamnese_create_validate_and_patch(client):
    r = client.post("/api/anamneses", json={
        "patient_id": "pat_1", "area": "voz", "status": "completed",
        "answers": {"queixa_principal": "Rouquidão há 3 meses",
                    "inicio": "Começou após quadro gripal."}})
    assert r.status_code == 201, r.text
    ana = r.json()
    assert ana["template_version"] == clinical_routes.ANAMNESE_TEMPLATE_VERSION

    unknown = client.post("/api/anamneses", json={
        "patient_id": "pat_1", "area": "voz",
        "answers": {"campo_inventado": "x"}})
    assert unknown.status_code == 422
    bad_option = client.post("/api/anamneses", json={
        "patient_id": "pat_1", "area": "audiologia",
        "answers": {"zumbido": "Muito demais"}})
    assert bad_option.status_code == 422
    missing_required = client.post("/api/anamneses", json={
        "patient_id": "pat_1", "area": "disfagia", "status": "completed",
        "answers": {"inicio_causa": "Após internação."}})
    assert missing_required.status_code == 422
    draft = client.post("/api/anamneses", json={
        "patient_id": "pat_1", "area": "disfagia", "status": "draft", "answers": {}})
    assert draft.status_code == 201

    patched = client.patch(f"/api/anamneses/{ana['anamnese_id']}", json={
        "answers": {"queixa_principal": "Rouquidão há 3 meses",
                    "uso_profissional_voz": "Professora, 6h/dia."}})
    assert patched.status_code == 200
    assert patched.json()["answers"]["uso_profissional_voz"]
    listed = client.get("/api/patients/pat_1/anamneses").json()
    assert {a["area"] for a in listed} == {"voz", "disfagia"}


def test_anamnese_patient_prefill_and_isolation(client):
    client.as_user(PATIENT_USER)
    ok = client.post("/api/anamneses", json={
        "patient_id": "pat_1", "area": "linguagem", "filled_by": "guardian",
        "answers": {"queixa_principal": "Fala poucas palavras."}})
    assert ok.status_code == 201, ok.text
    forged = client.post("/api/anamneses", json={
        "patient_id": "pat_1", "area": "linguagem", "filled_by": "professional",
        "answers": {}})
    assert forged.status_code == 403
    assert client.get("/api/patients/pat_2/anamneses").status_code == 404
    client.as_user(DOCTOR_B)
    assert client.get("/api/patients/pat_1/anamneses").status_code == 404
    assert client.patch(f"/api/anamneses/{ok.json()['anamnese_id']}",
                        json={"status": "completed"}).status_code == 404
