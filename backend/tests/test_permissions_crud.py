"""P0.9/P0.10: permissões por papel no backend + CRUD/conflitos.

Prova, via API (TestClient + Mongo mock):
- secretária sem flag clinical NÃO acessa prontuário (SOAP, protocolos,
  relatórios, atividades, anexos, voz, diários, nota privada, copiloto);
- flags agenda/clinical/financial são aplicadas na API (default-deny);
- paciente só acessa o próprio portal; isolamento entre clínicas vale;
- agenda: double-booking (profissional/sala) -> 409, inclusive
  remarcação e recorrência sem gravação parcial;
- paciente duplicado (mesmo CPF/e-mail na clínica) -> 409, com
  allow_duplicate=true como confirmação explícita;
- edições que faltavam: atividade, pacote, despesa, permissões da equipe.
"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("APP_ENV", "production")

import pytest
from fastapi.testclient import TestClient
from mongomock_motor import AsyncMongoMockClient

import core
import finance_routes
import server
from core import User, get_current_user, has_permission

CLINIC_A, CLINIC_B = "clinic_a", "clinic_b"

DOCTOR = User(user_id="doc_a", email="doc@a.com", name="Dra. A", role="doctor",
              clinic_id=CLINIC_A, owner_user_id=CLINIC_A)
DOCTOR_B = User(user_id="doc_b", email="doc@b.com", name="Dr. B", role="doctor",
                clinic_id=CLINIC_B, owner_user_id=CLINIC_B)


def secretary(**flags):
    perms = {"agenda": False, "clinical": False, "financial": False}
    perms.update(flags)
    return User(user_id="sec_1", email="sec@a.com", name="Secretária",
                role="secretary", clinic_id=CLINIC_A, owner_user_id=CLINIC_A,
                permissions=perms)


PATIENT = User(user_id="u_pat1", email="ana@x.com", name="Ana", role="patient",
               clinic_id=CLINIC_A, owner_user_id=CLINIC_A, patient_id="pat_1")


def run(coro):
    return asyncio.run(coro)


@pytest.fixture()
def api(monkeypatch):
    db = AsyncMongoMockClient()["test_db"]
    for module in (core, server, finance_routes):
        monkeypatch.setattr(module, "db", db)
    holder = {"user": DOCTOR}
    server.app.dependency_overrides[get_current_user] = lambda: holder["user"]

    async def seed():
        await db.patients.insert_many([
            {"patient_id": "pat_1", "clinic_id": CLINIC_A, "owner_user_id": CLINIC_A,
             "linked_user_id": "u_pat1", "name": "Ana", "email": "ana@x.com",
             "rg_cpf": "123.456.789-09", "chief_complaint": "rouquidão",
             "otorrhoea_diagnosis": "disfonia", "notes": "nota clínica",
             "status": "active"},
            {"patient_id": "pat_2", "clinic_id": CLINIC_A, "owner_user_id": CLINIC_A,
             "linked_user_id": "u_pat2", "name": "Beto", "email": "beto@x.com",
             "rg_cpf": "987.654.321-00", "status": "active"},
            {"patient_id": "pat_b", "clinic_id": CLINIC_B, "owner_user_id": CLINIC_B,
             "name": "Paciente B", "email": "ana@x.com",
             "rg_cpf": "12345678909", "status": "active"},
        ])
        await db.records.insert_one({
            "record_id": "rec_1", "patient_id": "pat_1", "clinic_id": CLINIC_A,
            "owner_user_id": CLINIC_A, "session_date": "2026-12-10",
            "subjective": "melhorou"})
        await db.activities.insert_one({
            "activity_id": "act_1", "patient_id": "pat_1", "clinic_id": CLINIC_A,
            "owner_user_id": CLINIC_A, "title": "Lax Vox", "type": "casa",
            "description": "5 min", "status": "in_progress",
            "days_completed": [False] * 7})
        await db.activities.insert_one({
            "activity_id": "act_2", "patient_id": "pat_2", "clinic_id": CLINIC_A,
            "owner_user_id": CLINIC_A, "title": "Do Beto", "type": "casa",
            "description": "x", "status": "in_progress",
            "days_completed": [False] * 7})
        await db.packages.insert_many([
            {"package_id": "pkg_paid", "clinic_id": CLINIC_A, "owner_user_id": CLINIC_A,
             "patient_id": "pat_1", "name": "Pacote pago", "amount": 800.0,
             "sessions": 8, "status": "paid"},
            {"package_id": "pkg_open", "clinic_id": CLINIC_A, "owner_user_id": CLINIC_A,
             "patient_id": "pat_1", "name": "Pacote aberto", "amount": 400.0,
             "sessions": 4, "status": "pending"},
        ])
        await db.team.insert_one({
            "id": "team_1", "clinic_id": CLINIC_A, "owner_user_id": CLINIC_A,
            "name": "Secretária", "email": "sec@a.com", "status": "Ativo",
            "permissions": {"agenda": True, "clinical": False, "financial": False}})

    run(seed())
    client = TestClient(server.app)
    client.db = db
    client.as_user = lambda user: holder.update(user=user)
    yield client
    server.app.dependency_overrides.pop(get_current_user, None)


def apt(start, end, **kw):
    payload = {"patient_id": "pat_1", "title": "Sessão", "type": "paciente",
               "start": start, "end": end, "room": "sala_1", "mode": "clinic"}
    payload.update(kw)
    return payload


# ---------------------------------------------------------------- permissões
def test_has_permission_defaults():
    assert has_permission(DOCTOR, "clinical")
    assert not has_permission(secretary(agenda=True), "clinical")
    assert not has_permission(secretary(), "agenda")
    assert not has_permission(PATIENT, "agenda")
    no_perms = User(user_id="s", email="s@a.com", name="S", role="secretary",
                    clinic_id=CLINIC_A, permissions=None)
    assert not has_permission(no_perms, "clinical")


def test_secretary_agenda_blocked_from_clinical_record(api):
    api.as_user(secretary(agenda=True))
    clinical_calls = [
        ("GET", "/api/records", {"params": {"patient_id": "pat_1"}}),
        ("GET", "/api/protocols", {"params": {"patient_id": "pat_1"}}),
        ("GET", "/api/reports", {"params": {"patient_id": "pat_1"}}),
        ("GET", "/api/activities", {"params": {"patient_id": "pat_1"}}),
        ("GET", "/api/attachments", {"params": {"patient_id": "pat_1"}}),
        ("GET", "/api/folders", {"params": {"patient_id": "pat_1"}}),
        ("GET", "/api/voice/analyses", {"params": {"patient_id": "pat_1"}}),
        ("GET", "/api/voice/challenges/attempts", {}),
        ("GET", "/api/patients/pat_1/diaries", {}),
        ("GET", "/api/patients/pat_1/private-note", {}),
        ("GET", "/api/reports/evolution/compile", {"params": {"patient_id": "pat_1"}}),
        ("GET", "/api/copilot/history/s1", {}),
        ("GET", "/api/templates", {}),
        ("POST", "/api/records", {"json": {"patient_id": "pat_1",
                                           "session_date": "2026-12-14"}}),
        ("POST", "/api/activities", {"json": {"patient_id": "pat_1", "title": "x",
                                              "type": "casa", "description": "y"}}),
        ("PATCH", "/api/activities/act_1", {"json": {"title": "hack"}}),
        ("DELETE", "/api/activities/act_1", {}),
    ]
    for method, url, kwargs in clinical_calls:
        resp = api.request(method, url, **kwargs)
        assert resp.status_code == 403, (method, url, resp.status_code, resp.text)
    # Agenda funciona, mas sem os campos clínicos do cadastro.
    resp = api.get("/api/patients")
    assert resp.status_code == 200
    ana = next(p for p in resp.json() if p["patient_id"] == "pat_1")
    assert "chief_complaint" not in ana and "notes" not in ana
    assert api.get("/api/appointments").status_code == 200
    # Financeiro também não.
    assert api.get("/api/packages").status_code == 403
    assert api.get("/api/patients/pat_1/financial").status_code == 403


def test_secretary_clinical_flag_unlocks_record_but_not_agenda_or_soap_write(api):
    api.as_user(secretary(clinical=True))
    assert api.get("/api/records", params={"patient_id": "pat_1"}).status_code == 200
    assert api.get("/api/activities", params={"patient_id": "pat_1"}).status_code == 200
    # Evolução SOAP continua ato do titular.
    assert api.post("/api/records", json={"patient_id": "pat_1",
                                          "session_date": "2026-12-14"}).status_code == 403
    assert api.get("/api/patients/pat_1/private-note").status_code == 403
    # Sem agenda/financeiro não lista pacientes nem agenda.
    assert api.get("/api/patients").status_code == 403
    assert api.get("/api/appointments").status_code == 403


def test_secretary_financial_flag_bills_but_owner_only_stays(api):
    api.as_user(secretary(financial=True))
    assert api.get("/api/packages").status_code == 200
    assert api.get("/api/finance/balance").status_code == 200
    assert api.get("/api/patients/pat_1/financial").status_code == 200
    assert api.get("/api/patients").status_code == 200  # p/ faturar
    assert api.get("/api/records", params={"patient_id": "pat_1"}).status_code == 403
    # Cofre (escrita), cartão e saque: só titular.
    assert api.post("/api/finance/vault",
                    json={"cpf_cnpj": "123"}).status_code == 403
    assert api.delete("/api/finance/card").status_code == 403
    assert api.post("/api/finance/bank/withdraw",
                    json={"amount": 10}).status_code == 403


def test_secretary_without_flags_only_dashboard_redacted(api):
    api.as_user(secretary())
    assert api.get("/api/patients").status_code == 403
    assert api.get("/api/appointments").status_code == 403
    assert api.get("/api/packages").status_code == 403
    resp = api.get("/api/dashboard/stats")
    assert resp.status_code == 200
    assert resp.json()["today_list"] == [] and resp.json()["records_count"] == 0
    assert api.get("/api/team").status_code == 403
    assert api.get("/api/settings").status_code == 403
    assert api.get("/api/audit-logs").status_code == 403


def test_patient_only_own_portal(api):
    api.as_user(PATIENT)
    resp = api.get("/api/portal/dashboard")
    assert resp.status_code == 200
    assert resp.json()["patient"]["patient_id"] == "pat_1"
    for method, url in [("GET", "/api/patients"), ("GET", "/api/patients/pat_1"),
                        ("GET", "/api/patients/pat_2"), ("GET", "/api/appointments"),
                        ("GET", "/api/packages"), ("GET", "/api/dashboard/stats"),
                        ("GET", "/api/team"), ("GET", "/api/settings")]:
        assert api.request(method, url).status_code == 403, (method, url)
    assert api.get("/api/records", params={"patient_id": "pat_1"}).status_code == 403
    # Completar atividade de outro paciente não altera a atividade dele.
    assert api.post("/api/portal/activities/complete",
                    json={"activity_id": "act_2"}).status_code == 200
    other = run(api.db.activities.find_one({"activity_id": "act_2"}))
    assert other["days_completed"] == [False] * 7


def test_doctor_full_access_and_clinic_isolation(api):
    api.as_user(DOCTOR)
    assert api.get("/api/records", params={"patient_id": "pat_1"}).status_code == 200
    assert api.post("/api/records", json={"patient_id": "pat_1",
                                          "session_date": "2026-12-14"}).status_code == 200
    assert api.get("/api/team").status_code == 200
    ana = api.get("/api/patients/pat_1").json()
    assert ana["chief_complaint"] == "rouquidão"
    # Outra clínica: paciente invisível (404), lista sem vazamento.
    api.as_user(DOCTOR_B)
    assert api.get("/api/patients/pat_1").status_code == 404
    ids = [p["patient_id"] for p in api.get("/api/patients").json()]
    assert ids == ["pat_b"]


# ------------------------------------------------------------------- agenda
def test_double_booking_professional_and_room(api):
    api.as_user(secretary(agenda=True))
    assert api.post("/api/appointments", json=apt(
        "2026-12-15T13:00:00Z", "2026-12-15T14:00:00Z")).status_code == 200
    # Mesmo profissional, outra sala -> conflito de profissional.
    resp = api.post("/api/appointments", json=apt(
        "2026-12-15T13:30:00Z", "2026-12-15T14:30:00Z", room="sala_2"))
    assert resp.status_code == 409
    detail = resp.json()["detail"]
    assert detail["code"] == "appointment_conflict"
    assert detail["conflicts"][0]["reason"] == "professional"
    assert "Conflito de agenda" in detail["message"]
    # Outro profissional, mesma sala física -> conflito de sala.
    resp = api.post("/api/appointments", json=apt(
        "2026-12-15T13:30:00Z", "2026-12-15T14:30:00Z",
        professional_id="prof_2"))
    assert resp.status_code == 409
    assert resp.json()["detail"]["conflicts"][0]["reason"] == "room"
    # Outro profissional + teleatendimento (não ocupa sala) -> ok.
    assert api.post("/api/appointments", json=apt(
        "2026-12-15T13:30:00Z", "2026-12-15T14:30:00Z",
        professional_id="prof_2", mode="telehealth")).status_code == 200
    # Encostado (fim == início) não conflita.
    assert api.post("/api/appointments", json=apt(
        "2026-12-15T14:00:00Z", "2026-12-15T15:00:00Z")).status_code == 200
    # Horário inválido -> 400 (não 500).
    assert api.post("/api/appointments", json=apt(
        "2026-12-15T16:00:00Z", "2026-12-15T15:00:00Z")).status_code == 400
    assert api.post("/api/appointments", json=apt(
        "não-é-data", "2026-12-15T15:00:00Z")).status_code == 400


def test_reschedule_conflict_and_cancel_frees_slot(api):
    api.as_user(DOCTOR)
    first = api.post("/api/appointments", json=apt(
        "2026-12-15T13:00:00Z", "2026-12-15T14:00:00Z")).json()
    second = api.post("/api/appointments", json=apt(
        "2026-12-15T15:00:00Z", "2026-12-15T16:00:00Z")).json()
    # Remarcar o segundo para cima do primeiro -> 409.
    resp = api.patch(f"/api/appointments/{second['appointment_id']}",
                     json={"start": "2026-12-15T13:30:00Z",
                           "end": "2026-12-15T14:30:00Z"})
    assert resp.status_code == 409
    assert resp.json()["detail"]["code"] == "appointment_conflict"
    # Editar sem mudar horário (status) não conflita consigo mesmo.
    assert api.patch(f"/api/appointments/{first['appointment_id']}",
                     json={"status": "done"}).status_code == 200
    # Cancelar libera o horário.
    assert api.patch(f"/api/appointments/{first['appointment_id']}",
                     json={"status": "cancelled"}).status_code == 200
    assert api.patch(f"/api/appointments/{second['appointment_id']}",
                     json={"start": "2026-12-15T13:30:00Z",
                           "end": "2026-12-15T14:30:00Z"}).status_code == 200
    assert api.patch("/api/appointments/inexistente",
                     json={"status": "done"}).status_code == 404
    assert api.delete("/api/appointments/inexistente").status_code == 404


def test_recurrence_conflict_writes_nothing(api):
    api.as_user(DOCTOR)
    # Bloqueio na 2ª ocorrência semanal (22/12).
    assert api.post("/api/appointments", json=apt(
        "2026-12-22T13:00:00Z", "2026-12-22T14:00:00Z",
        type="block", patient_id=None, title="Bloqueio")).status_code == 200
    resp = api.post("/api/appointments", json=apt(
        "2026-12-15T13:00:00Z", "2026-12-15T14:00:00Z", recurrence="weekly"))
    assert resp.status_code == 409
    count = run(api.db.appointments.count_documents({"clinic_id": CLINIC_A}))
    assert count == 1  # nenhuma ocorrência parcial gravada


def test_conflict_does_not_cross_clinics(api):
    api.as_user(DOCTOR_B)
    assert api.post("/api/appointments", json={
        "patient_id": "pat_b", "title": "Sessão B", "type": "paciente",
        "start": "2026-12-15T13:00:00Z", "end": "2026-12-15T14:00:00Z",
        "room": "sala_1", "mode": "clinic"}).status_code == 200
    api.as_user(DOCTOR)
    assert api.post("/api/appointments", json=apt(
        "2026-12-15T13:00:00Z", "2026-12-15T14:00:00Z")).status_code == 200


# ---------------------------------------------------------------- duplicidade
def test_duplicate_patient_cpf_email_and_override(api):
    api.as_user(secretary(agenda=True))
    # Mesmo CPF, formatação diferente.
    resp = api.post("/api/patients", json={
        "name": "Ana Clone", "rg_cpf": "12345678909", "email": "outra@x.com"})
    assert resp.status_code == 409
    detail = resp.json()["detail"]
    assert detail["code"] == "duplicate_patient"
    assert detail["matches"][0]["patient_id"] == "pat_1"
    assert detail["matches"][0]["matched_on"] == ["cpf"]
    # Mesmo e-mail, caixa diferente.
    resp = api.post("/api/patients", json={"name": "Outra", "email": "ANA@x.com"})
    assert resp.status_code == 409
    assert resp.json()["detail"]["matches"][0]["matched_on"] == ["email"]
    # CPF do responsável legal também conta.
    resp = api.post("/api/patients", json={
        "name": "Filho da Ana", "has_responsible": True,
        "responsible": {"name": "Ana", "relationship": "mãe",
                        "cpf": "123.456.789-09"}})
    assert resp.status_code == 409
    # Confirmação explícita cadastra e devolve o aviso.
    resp = api.post("/api/patients", json={
        "name": "Irmão da Ana", "email": "ana@x.com", "allow_duplicate": True})
    assert resp.status_code == 200
    assert resp.json()["duplicate_warning"]["matches"][0]["patient_id"] == "pat_1"
    # Sem duplicidade: sem aviso.
    resp = api.post("/api/patients", json={"name": "Novo", "email": "novo@x.com"})
    assert resp.status_code == 200 and "duplicate_warning" not in resp.json()


def test_duplicate_is_per_clinic_and_checked_on_edit(api):
    # Mesmo CPF/e-mail em outra clínica não bloqueia.
    api.as_user(DOCTOR_B)
    assert api.post("/api/patients", json={
        "name": "Xará", "rg_cpf": "987.654.321-00"}).status_code == 200
    api.as_user(DOCTOR)
    # Editar e-mail para um já usado -> 409; manter o próprio -> ok.
    resp = api.patch("/api/patients/pat_2", json={"email": "ana@x.com"})
    assert resp.status_code == 409
    assert resp.json()["detail"]["code"] == "duplicate_patient"
    assert api.patch("/api/patients/pat_2",
                     json={"email": "beto@x.com", "phone": "119999"}).status_code == 200
    # Allowlist: não dá para mover de clínica nem trocar vínculo.
    resp = api.patch("/api/patients/pat_2",
                     json={"clinic_id": CLINIC_B, "linked_user_id": "hacker"})
    assert resp.status_code == 200
    assert resp.json()["clinic_id"] == CLINIC_A
    assert resp.json()["linked_user_id"] == "u_pat2"


# ---------------------------------------------------------------------- CRUD
def test_activity_package_expense_team_edits(api):
    api.as_user(secretary(clinical=True, financial=True))
    resp = api.patch("/api/activities/act_1",
                     json={"title": "Lax Vox 2x", "status": "completed",
                           "patient_id": "pat_2"})
    assert resp.status_code == 200
    assert resp.json()["title"] == "Lax Vox 2x"
    assert resp.json()["patient_id"] == "pat_1"  # fora da allowlist
    assert api.patch("/api/activities/act_1",
                     json={"status": "voando"}).status_code == 400
    assert api.patch("/api/activities/nada", json={"title": "x"}).status_code == 404
    assert api.delete("/api/activities/act_1").status_code == 200
    assert api.delete("/api/activities/act_1").status_code == 404

    resp = api.patch("/api/packages/pkg_open", json={"amount": 450, "sessions": 5})
    assert resp.status_code == 200 and resp.json()["amount"] == 450.0
    assert api.patch("/api/packages/pkg_open", json={"amount": -1}).status_code == 400
    assert api.delete("/api/packages/pkg_paid").status_code == 409
    assert api.delete("/api/packages/pkg_open").status_code == 200
    assert api.delete("/api/packages/pkg_open").status_code == 404

    created = api.post("/api/finance/expenses", json={
        "description": "Aluguel", "amount": 1500, "due_date": "2026-12-20"})
    assert created.status_code == 200
    expense_id = created.json()["expense_id"]
    assert created.json()["clinic_id"] == CLINIC_A  # tenant da clínica
    assert any(e["expense_id"] == expense_id
               for e in api.get("/api/finance/expenses").json())
    resp = api.patch(f"/api/finance/expenses/{expense_id}",
                     json={"amount": 1600, "status": "paid"})
    assert resp.status_code == 200 and resp.json()["status"] == "paid"
    assert api.delete(f"/api/finance/expenses/{expense_id}").status_code == 200
    assert api.delete(f"/api/finance/expenses/{expense_id}").status_code == 404

    # Equipe: só titular edita permissões; merge flag a flag.
    assert api.patch("/api/team/team_1",
                     json={"permissions": {"clinical": True}}).status_code == 403
    api.as_user(DOCTOR)
    resp = api.patch("/api/team/team_1", json={"permissions": {"clinical": True}})
    assert resp.status_code == 200
    assert resp.json()["permissions"] == {"agenda": True, "clinical": True,
                                          "financial": False}
    assert api.patch("/api/team/team_1",
                     json={"permissions": {"admin": True}}).status_code == 400
    assert api.patch("/api/team/nada", json={"name": "x"}).status_code == 404
