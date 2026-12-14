"""Ficha do paciente: fonte única de verdade (dedup 2026-12-14).

Prova, nos endpoints reais de criar/editar/detalhar/listar, que:
- idade deriva de birth_date (age não é gravado nem vence a derivada);
- has_responsible deriva do objeto responsible (flag não é gravada);
- notes não é gravado/devolvido na ficha; a nota privada canônica é
  private_notes e a nota legada em texto puro segue legível por lá;
- aliases legados (diagnosis/gender/cpf) dobram no campo canônico;
- registro legado completo carrega sem perda e sem duplicata na tela.
"""
import asyncio, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("APP_ENV", "production")
from cryptography.fernet import Fernet
os.environ.setdefault("ENCRYPTION_KEY", Fernet.generate_key().decode())

import pytest
from fastapi import HTTPException
from mongomock_motor import AsyncMongoMockClient

import core
import server
from core import User
from calculations import age_from_birth_date
from patient_ficha import patient_view, normalize_patient_write, derived_age

DOCTOR = User(user_id="doc1", email="doc@vox.dev", name="Doc",
              role="doctor", clinic_id="doc1")


@pytest.fixture(autouse=True)
def fake_db(monkeypatch):
    db = AsyncMongoMockClient()["test_db"]
    monkeypatch.setattr(core, "db", db)
    monkeypatch.setattr(server, "db", db)
    return db


def run(coro):
    return asyncio.get_event_loop_policy().new_event_loop().run_until_complete(coro)


def stored(fake_db, patient_id):
    return run(fake_db.patients.find_one({"patient_id": patient_id}, {"_id": 0}))


# ---------- criação ----------

def test_create_stores_only_canonical_fields(fake_db):
    created = run(server.create_patient(server.PatientCreate(
        name="  Maria Clara  ", birth_date="2016-12-14", age=99,
        has_responsible=False,
        responsible={"name": "Ana", "relationship": "Mãe", "cpf": "111"},
        notes="segredo em texto puro", diagnosis="Fenda glótica",
        gender="f", cpf="222", email="", phone=" (19) 99999-0000 ",
    ), user=DOCTOR))

    doc = stored(fake_db, created["patient_id"])
    # Duplicatas não gravadas; aliases dobrados no canônico.
    for field in ("age", "has_responsible", "notes",
                  "diagnosis", "gender", "cpf"):
        assert field not in doc
    assert doc["otorrhoea_diagnosis"] == "Fenda glótica"
    assert doc["biological_sex"] == "feminino"
    assert doc["rg_cpf"] == "222"
    assert doc["name"] == "Maria Clara"
    assert doc["email"] is None  # "" e ausente são o mesmo "sem dado"
    assert doc["phone"] == "(19) 99999-0000"

    # Resposta: derivados calculados da fonte, uma vez cada.
    assert created["age"] == age_from_birth_date("2016-12-14") != 99
    assert created["has_responsible"] is True  # do objeto, não da flag
    assert "notes" not in created


def test_create_without_responsible_or_sex_invents_nothing(fake_db):
    created = run(server.create_patient(server.PatientCreate(
        name="João", has_responsible=True,
        responsible={"name": "", "relationship": "", "cpf": ""},
        biological_sex="",
    ), user=DOCTOR))
    assert created["responsible"] is None
    assert created["has_responsible"] is False  # flag sozinha não inventa
    assert created["biological_sex"] is None   # sem default fabricado
    assert created["gender_identity"] is None
    assert created["age"] is None


def test_create_canonical_field_wins_over_legacy_alias(fake_db):
    created = run(server.create_patient(server.PatientCreate(
        name="Lia", otorrhoea_diagnosis="Nódulos", diagnosis="Antigo",
        rg_cpf="999", cpf="111",
    ), user=DOCTOR))
    assert created["otorrhoea_diagnosis"] == "Nódulos"
    assert created["rg_cpf"] == "999"


# ---------- edição ----------

def test_patch_edits_canonical_and_ignores_duplicates(fake_db):
    created = run(server.create_patient(server.PatientCreate(
        name="Maria", birth_date="2016-12-14"), user=DOCTOR))
    pid = created["patient_id"]

    edited = run(server.update_patient(pid, {
        "phone": "(19) 98888-1111", "age": 99, "notes": "não gravar",
        "has_responsible": True, "diagnosis": "Edema",
    }, user=DOCTOR))
    assert edited["phone"] == "(19) 98888-1111"
    assert edited["otorrhoea_diagnosis"] == "Edema"
    assert edited["age"] == age_from_birth_date("2016-12-14")
    assert edited["has_responsible"] is False
    doc = stored(fake_db, pid)
    for field in ("age", "has_responsible", "notes", "diagnosis"):
        assert field not in doc

    # Payload só com duplicatas: nada muda, nada quebra.
    same = run(server.update_patient(pid, {"age": 5, "notes": "x"}, user=DOCTOR))
    assert same["phone"] == "(19) 98888-1111"


def test_patch_rejects_invalid_canonical_values(fake_db):
    created = run(server.create_patient(
        server.PatientCreate(name="Maria"), user=DOCTOR))
    for payload in ({"status": "sumiu"}, {"birth_date": "14/12/2016"},
                    {"biological_sex": "outro"}, {"name": "  "}):
        with pytest.raises(HTTPException) as e:
            run(server.update_patient(created["patient_id"], payload, user=DOCTOR))
        assert e.value.status_code == 422


def test_patch_status_and_responsible_roundtrip(fake_db):
    created = run(server.create_patient(
        server.PatientCreate(name="Maria"), user=DOCTOR))
    pid = created["patient_id"]
    edited = run(server.update_patient(pid, {
        "status": "discharged",
        "responsible": {"name": "Ana", "relationship": "", "cpf": ""},
    }, user=DOCTOR))
    assert edited["status"] == "discharged"
    assert edited["has_responsible"] is True
    assert edited["responsible"] == {
        "name": "Ana", "relationship": None, "cpf": None}
    cleared = run(server.update_patient(
        pid, {"responsible": None}, user=DOCTOR))
    assert cleared["responsible"] is None
    assert cleared["has_responsible"] is False


# ---------- legado: detalhe/lista carregam sem perda ----------

LEGACY = {
    "patient_id": "pat_legacy", "clinic_id": "doc1", "owner_user_id": "doc1",
    "name": "Paciente Legado", "birth_date": "2016-12-14", "age": 99,
    "diagnosis": "Disfonia funcional", "gender": "m", "cpf": "333",
    "has_responsible": False,  # diverge do objeto: objeto vence
    "responsible": {"name": "Pai Legado", "relationship": "Pai", "cpf": "444"},
    "notes": "nota antiga em texto puro",
    "chief_complaint": "rouquidão", "email": "", "status": "active",
}


def test_legacy_record_detail_and_list(fake_db):
    run(fake_db.patients.insert_one(dict(LEGACY)))
    detail = run(server.get_patient("pat_legacy", user=DOCTOR))
    assert detail["age"] == age_from_birth_date("2016-12-14")  # não 99
    assert detail["otorrhoea_diagnosis"] == "Disfonia funcional"
    assert detail["biological_sex"] == "masculino"
    assert detail["rg_cpf"] == "333"
    assert detail["has_responsible"] is True
    assert detail["responsible"]["name"] == "Pai Legado"
    assert detail["email"] is None
    # Aliases e nota em texto puro não vazam duplicados na ficha.
    for field in ("diagnosis", "gender", "cpf", "notes"):
        assert field not in detail

    listed = run(server.list_patients(user=DOCTOR))
    assert [p["patient_id"] for p in listed] == ["pat_legacy"]
    assert listed[0]["age"] == detail["age"]
    assert "notes" not in listed[0]

    # Nada foi apagado do documento gravado.
    doc = stored(fake_db, "pat_legacy")
    assert doc["notes"] == "nota antiga em texto puro"
    assert doc["diagnosis"] == "Disfonia funcional"


def test_legacy_age_only_record_still_shows_age(fake_db):
    # Sem birth_date, o age legado é a única fonte: continua legível.
    run(fake_db.patients.insert_one({
        "patient_id": "pat_old", "clinic_id": "doc1",
        "owner_user_id": "doc1", "name": "Sem Nascimento", "age": 45,
        "diagnosis": "Disfonia funcional (teste)", "status": "active"}))
    detail = run(server.get_patient("pat_old", user=DOCTOR))
    assert detail["age"] == 45
    assert detail["otorrhoea_diagnosis"] == "Disfonia funcional (teste)"


def test_legacy_private_note_readable_then_encrypted_wins(fake_db):
    run(fake_db.patients.insert_one(dict(LEGACY)))
    note = run(server.get_private_note("pat_legacy", user=DOCTOR))
    assert note == {"note": "nota antiga em texto puro"}

    run(server.save_private_note(
        "pat_legacy", {"note": "nota nova"}, user=DOCTOR))
    note = run(server.get_private_note("pat_legacy", user=DOCTOR))
    assert note == {"note": "nota nova"}
    doc = run(fake_db.private_notes.find_one(
        {"patient_id": "pat_legacy"}, {"_id": 0}))
    assert doc["note_enc"].startswith("enc:")
    assert "nota nova" not in doc["note_enc"]


# ---------- unidade: normalização/visão ----------

def test_normalize_and_view_units():
    assert derived_age({"birth_date": "2016-12-14", "age": 99}) == \
        age_from_birth_date("2016-12-14")
    assert derived_age({"age": "45"}) == 45
    assert derived_age({"age": 999}) is None
    assert derived_age({}) is None
    # Campos de outros fluxos passam intactos na edição.
    assert normalize_patient_write({"goals": "projeção"}) == \
        {"goals": "projeção"}
    view = patient_view({"name": "X", "has_responsible": True,
                         "responsible": {"name": "  "}})
    assert view["has_responsible"] is False and view["responsible"] is None
