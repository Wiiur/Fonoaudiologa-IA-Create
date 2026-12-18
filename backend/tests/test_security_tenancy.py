import asyncio, hashlib, os, sys
from datetime import datetime, timezone, timedelta
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("APP_ENV", "production")
import pytest
from fastapi import HTTPException
from mongomock_motor import AsyncMongoMockClient
import core
from core import (User, get_current_user, verify_patient_ownership, tenant_filter,
                  hash_password, verify_password, password_needs_rehash, hash_token)
from calculations import qvv_scores, pix_net_amount, evolution, age_from_birth_date, adherence_pct

@pytest.fixture(autouse=True)
def fake_db(monkeypatch):
    db = AsyncMongoMockClient()["test_db"]
    monkeypatch.setattr(core, "db", db)
    return db

def run(coro):
    return asyncio.get_event_loop_policy().new_event_loop().run_until_complete(coro)

def test_unauthenticated_is_401_not_doctor_fallback():
    with pytest.raises(HTTPException) as e:
        run(get_current_user(session_token=None, authorization=None))
    assert e.value.status_code == 401

def test_expired_session_rejected(fake_db):
    async def seed():
        await fake_db.users.insert_one({"user_id": "doc1", "email": "a@a.com", "name": "A", "role": "doctor"})
        await fake_db.user_sessions.insert_one({
            "user_id": "doc1", "session_token_hash": hash_token("tok"),
            "expires_at": (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()})
    run(seed())
    with pytest.raises(HTTPException):
        run(get_current_user(session_token="tok", authorization=None))

def test_valid_session_preserves_role(fake_db):
    async def seed():
        await fake_db.users.insert_one({"user_id": "sec1", "email": "s@a.com", "name": "S",
                                        "role": "secretary", "clinic_id": "doc1"})
        await fake_db.user_sessions.insert_one({
            "user_id": "sec1", "session_token_hash": hash_token("tok2"),
            "expires_at": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()})
    run(seed())
    user = run(get_current_user(session_token="tok2", authorization=None))
    assert user.role == "secretary" and core.tenant_id(user) == "doc1"

def test_cross_clinic_patient_is_404(fake_db):
    async def seed():
        await fake_db.patients.insert_one({"patient_id": "pat_b", "clinic_id": "clinic_b",
                                           "owner_user_id": "clinic_b", "name": "B"})
        await fake_db.patients.insert_one({"patient_id": "pat_a", "clinic_id": "clinic_a",
                                           "owner_user_id": "clinic_a", "name": "A"})
    run(seed())
    doc_a = User(user_id="clinic_a", email="a@a.com", name="A", role="doctor", clinic_id="clinic_a")
    assert run(verify_patient_ownership("pat_a", doc_a))["name"] == "A"
    with pytest.raises(HTTPException) as e:
        run(verify_patient_ownership("pat_b", doc_a))
    assert e.value.status_code == 404

def test_patient_cannot_access_other_patient(fake_db):
    async def seed():
        await fake_db.patients.insert_one({"patient_id": "pat_1", "clinic_id": "c1",
                                           "owner_user_id": "c1", "linked_user_id": "u1", "name": "Um"})
        await fake_db.patients.insert_one({"patient_id": "pat_2", "clinic_id": "c1",
                                           "owner_user_id": "c1", "linked_user_id": "u2", "name": "Dois"})
    run(seed())
    pat = User(user_id="u1", email="p@a.com", name="Um", role="patient", clinic_id="c1")
    assert run(verify_patient_ownership("pat_1", pat))["name"] == "Um"
    with pytest.raises(HTTPException):
        run(verify_patient_ownership("pat_2", pat))

def test_passwords_bcrypt_and_legacy_migration():
    h = hash_password("senha-forte-123")
    assert h.startswith("$2") and verify_password("senha-forte-123", h)
    assert not verify_password("errada", h)
    legacy = hashlib.sha256(b"antiga").hexdigest()
    assert verify_password("antiga", legacy) and password_needs_rehash(legacy)
    assert not password_needs_rehash(h)

def test_admin_secret_has_no_default():
    assert core.ADMIN_SECRET_KEY == os.getenv("ADMIN_SECRET_KEY", "")
    assert core.ALLOW_DEV_BYPASS is False

def test_tenant_filter_scopes():
    u = User(user_id="doc1", email="a@a.com", name="A", clinic_id="clinic1")
    f = tenant_filter(u, {"patient_id": "p1"})
    assert f["$and"][0] == {"patient_id": "p1"}
    # fail-closed: pelo menos um campo do tenant E nenhum campo de outro
    scope = f["$and"][1]["$and"]
    assert {"clinic_id": "clinic1"} in scope[0]["$or"]
    assert {"clinic_id": {"$exists": False}} in scope[1]["$or"]
    assert {"owner_user_id": {"$exists": False}} in scope[2]["$or"]

def test_qvv_scores_bounds():
    assert qvv_scores({f"q{i}": 1 for i in range(1, 11)})["total"] == 100
    assert qvv_scores({f"q{i}": 5 for i in range(1, 11)})["total"] == 0
    mid = qvv_scores({f"q{i}": 3 for i in range(1, 11)})
    assert mid == {"fisico": 50.0, "socio_emocional": 50.0, "total": 50.0}
    with pytest.raises(ValueError):
        qvv_scores({"q1": 9})

def test_money_evolution_age_adherence():
    assert pix_net_amount(100, 1.99) == 98.01
    assert pix_net_amount(1, 1.99) == 0.0
    assert evolution(2.0, 1.0, True)["status"] == "melhora"
    assert evolution(20, 25, False)["status"] == "melhora"
    assert evolution(None, 1)["percentual"] == "N/A"
    from datetime import date
    assert age_from_birth_date("2014-12-15", date(2026, 12, 14)) == 11
    assert age_from_birth_date("2014-12-14", date(2026, 12, 14)) == 12
    assert adherence_pct([True, True, False, False]) == 50.0

def test_team_session_preserves_permissions(fake_db):
    # Regressão E2E 2026-12-14: /auth/me descartava permissions da equipe e
    # a secretária com agenda=true era bloqueada em /patients e /agenda.
    async def seed():
        await fake_db.team.insert_one({
            "id": "team1", "email": "sec@a.com", "name": "Sec", "role": "secretary",
            "clinic_id": "doc1", "owner_user_id": "doc1", "status": "Ativo",
            "permissions": {"agenda": True, "clinical": False, "financial": False}})
        await fake_db.user_sessions.insert_one({
            "user_id": "team1", "session_token_hash": hash_token("tok3"),
            "expires_at": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()})
    run(seed())
    user = run(get_current_user(session_token="tok3", authorization=None))
    assert user.role == "secretary"
    assert user.permissions == {"agenda": True, "clinical": False, "financial": False}
    assert core.tenant_id(user) == "doc1"
