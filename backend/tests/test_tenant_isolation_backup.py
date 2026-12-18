"""Regressão 2026-12-18: paciente inativo de uma clínica aparecia em outra
+ backup criptografado 2x/dia.

Causa: tenant_filter era $or puro (clinic_id OU owner_user_id). Documento
com clinic_id da clínica A e owner_user_id da clínica B era visível nas
duas. Agora é fail-closed: todos os campos de tenant presentes precisam
apontar para a mesma clínica.
"""
import asyncio
import base64
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("APP_ENV", "production")

import pytest
from fastapi import HTTPException
from mongomock_motor import AsyncMongoMockClient

import backup as bk
import core
from core import User, stamp_tenant, tenant_filter, verify_patient_ownership
from scripts.migrate_tenants import tenant_repair, user_repair

DOC_A = User(user_id="clinic_a", email="a@a.com", name="A",
             role="doctor", clinic_id="clinic_a")
DOC_B = User(user_id="clinic_b", email="b@b.com", name="B",
             role="doctor", clinic_id="clinic_b")


@pytest.fixture()
def fake_db(monkeypatch):
    db = AsyncMongoMockClient()["test_db"]
    monkeypatch.setattr(core, "db", db)
    return db


def run(coro):
    return asyncio.get_event_loop_policy().new_event_loop().run_until_complete(coro)


def seed_patients(db):
    async def _seed():
        await db.patients.insert_many([
            # inativo da clínica A, consistente
            {"patient_id": "inativo_a", "clinic_id": "clinic_a",
             "owner_user_id": "clinic_a", "status": "inactive", "name": "Inativo A"},
            # inativo inconsistente: clinic de A, owner de B (o vazamento)
            {"patient_id": "inativo_mismatch", "clinic_id": "clinic_a",
             "owner_user_id": "clinic_b", "status": "inactive", "name": "Mismatch"},
            # legado só owner / só clinic
            {"patient_id": "legado_owner", "owner_user_id": "clinic_a",
             "status": "active", "name": "Legado Owner"},
            {"patient_id": "legado_clinic", "clinic_id": "clinic_a",
             "status": "active", "name": "Legado Clinic"},
            # sem tenant: quarentena
            {"patient_id": "orfao", "status": "inactive", "name": "Órfão"},
            {"patient_id": "ativo_b", "clinic_id": "clinic_b",
             "owner_user_id": "clinic_b", "status": "active", "name": "Ativo B"},
        ])
    run(_seed())


def listed_ids(db, user):
    docs = run(db.patients.find(tenant_filter(user), {"_id": 0}).to_list(100))
    return {d["patient_id"] for d in docs}


def test_inactive_patient_never_crosses_clinic(fake_db):
    seed_patients(fake_db)
    assert listed_ids(fake_db, DOC_A) == {
        "inativo_a", "legado_owner", "legado_clinic"}
    assert listed_ids(fake_db, DOC_B) == {"ativo_b"}


def test_mismatched_and_orphan_invisible_to_both(fake_db):
    seed_patients(fake_db)
    for user in (DOC_A, DOC_B):
        for pid in ("inativo_mismatch", "orfao"):
            with pytest.raises(HTTPException) as exc:
                run(verify_patient_ownership(pid, user))
            assert exc.value.status_code == 404


def test_stamp_tenant_overrides_foreign_fields():
    doc = stamp_tenant({"clinic_id": "clinic_b",
                        "owner_user_id": "clinic_b"}, DOC_A)
    assert doc == {"clinic_id": "clinic_a", "owner_user_id": "clinic_a"}


def test_migration_repair_rules():
    assert tenant_repair({"clinic_id": "a", "owner_user_id": "a"}) == (None, "ok")
    assert tenant_repair({"owner_user_id": "a"})[0] == {"clinic_id": "a"}
    assert tenant_repair({"clinic_id": "a"})[0] == {"owner_user_id": "a"}
    updates, cat = tenant_repair({"clinic_id": "a", "owner_user_id": "b"})
    assert updates == {"clinic_id": "b"} and cat == "mismatch_owner_wins"
    assert tenant_repair({}) == (None, "quarantine_no_tenant")
    updates, _ = user_repair({"user_id": "doc1", "role": "doctor",
                              "clinic_id": "outra"})
    assert updates == {"clinic_id": "doc1", "owner_user_id": "doc1"}


# ---------------- backup ----------------

KEY = base64.b64encode(b"k" * 32).decode()


class FakeCollection:
    def __init__(self, docs):
        self.docs = docs

    def find(self, _query):
        return list(self.docs)

    def delete_many(self, _query):
        self.docs = []

    def insert_many(self, docs):
        self.docs.extend(docs)


class FakeDB:
    name = "fono_db"

    def __init__(self, data):
        self.data = {n: FakeCollection(list(d)) for n, d in data.items()}

    def list_collection_names(self):
        return list(self.data)

    def __getitem__(self, name):
        return self.data.setdefault(name, FakeCollection([]))


def test_backup_encrypt_verify_restore_roundtrip(tmp_path):
    key = bk.load_key(KEY)
    source = FakeDB({"patients": [{"patient_id": "p1", "name": "Fictício",
                                   "status": "inactive"}],
                     "users": [{"user_id": "doc1"}]})
    files = tmp_path / "storage"
    (files / "voice").mkdir(parents=True)
    (files / "voice" / "a.wav").write_bytes(b"RIFFfake")
    dest = bk.LocalDestination(str(tmp_path / "backups"))
    manifest = bk.run_backup(source, [dest], key, files_dir=files)
    blob = (tmp_path / "backups" / manifest["name"]).read_bytes()
    assert b"Fict" not in blob and blob.startswith(bk.MAGIC)  # criptografado
    info = bk.verify_blob(blob, manifest, key)
    assert info["collection_counts"] == {"patients": 1, "users": 1}
    assert info["file_count"] == 1
    target = FakeDB({})
    out = tmp_path / "restored"
    bk.restore_blob(blob, manifest, key, target, files_dir=out)
    assert target["patients"].docs[0]["patient_id"] == "p1"
    assert (out / "voice" / "a.wav").read_bytes() == b"RIFFfake"
    with pytest.raises(Exception):  # chave errada não abre
        bk.verify_blob(blob, manifest, bk.load_key(base64.b64encode(b"x" * 32).decode()))
    tampered = blob[:-1] + bytes([blob[-1] ^ 1])
    with pytest.raises(ValueError):  # hash confere antes de descriptografar
        bk.verify_blob(tampered, manifest, key)


def test_backup_fails_closed_without_key_or_offsite(monkeypatch):
    with pytest.raises(RuntimeError):
        bk.load_key("")
    with pytest.raises(RuntimeError):
        bk.load_key(base64.b64encode(b"curta").decode())
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.delenv("BACKUP_GCS_BUCKET", raising=False)
    monkeypatch.setenv("BACKUP_DIR", "/tmp/vox-backup-test")
    monkeypatch.delenv("ALLOW_LOCAL_BACKUP", raising=False)
    with pytest.raises(RuntimeError):  # produção exige offsite
        bk.destinations_from_env()


def test_backup_retention_twice_daily_plus_monthly():
    now = datetime(2026, 12, 18, 21, 0, tzinfo=timezone.utc)
    names = [bk.backup_name(now - timedelta(hours=12 * i)) for i in range(80)]
    names += ["vox-backup-20260105T090000Z.tar.gz.enc",   # 1º de jan/2026
              "vox-backup-20260120T090000Z.tar.gz.enc",   # meio de jan
              "arquivo-estranho.txt"]
    expired = bk.expired_backups(names, now, retention_days=35)
    assert bk.backup_name(now) not in expired
    assert "vox-backup-20260120T090000Z.tar.gz.enc" in expired
    assert "vox-backup-20260105T090000Z.tar.gz.enc" not in expired  # mensal
    assert "arquivo-estranho.txt" not in expired  # nunca apaga o desconhecido
    assert len([n for n in names if n not in expired]) >= 70  # 35d x 2/dia
