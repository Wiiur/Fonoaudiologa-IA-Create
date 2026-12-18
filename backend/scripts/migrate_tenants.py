"""Migração/reparo de tenant: clinic_id == owner_user_id em todo documento.

Uso: MONGO_URL=... DB_NAME=fono_db python scripts/migrate_tenants.py [--apply]
Sem --apply: dry-run, só contagens (nenhum nome/e-mail de paciente no log).
Com --apply: repara e cria índices. Idempotente. Rode backup ANTES.

Regras (owner_user_id = titular que criou o documento, é a fonte da verdade;
não existe transferência de paciente entre clínicas no produto):
- só owner_user_id        -> clinic_id := owner_user_id
- só clinic_id            -> owner_user_id := clinic_id
- os dois, diferentes     -> clinic_id := owner_user_id (era o vazamento:
                             o filtro antigo $or mostrava o documento nas
                             duas clínicas; o novo é fail-closed e esconde
                             das duas até este reparo)
- nenhum dos dois         -> QUARENTENA: não inventa clínica, só reporta a
                             contagem; documento fica invisível até o
                             responsável atribuir manualmente.
- users doctor            -> clinic_id := user_id, owner_user_id := user_id
- users patient/secretary -> owner vence, igual às coleções.
"""
import asyncio, os, sys
from motor.motor_asyncio import AsyncIOMotorClient

COLLECTIONS = ["patients", "appointments", "activities", "folders", "attachments",
               "reports", "protocols", "records", "voice_analyses", "voice_challenges",
               "packages", "charges", "expenses", "withdrawals", "covenants", "nfse",
               "financial_vault", "team", "templates", "settings", "audit_logs",
               "copilot_messages", "patient_invites", "patient_records",
               "consents", "therapeutic_plans", "therapeutic_goals", "anamneses",
               "clinical_documents", "private_notes", "challenges"]


def tenant_repair(doc: dict):
    """Retorna (updates|None, categoria). Puro, testável sem banco."""
    clinic = doc.get("clinic_id") or None
    owner = doc.get("owner_user_id") or None
    if clinic and owner:
        if clinic == owner:
            return None, "ok"
        return {"clinic_id": owner}, "mismatch_owner_wins"
    if owner:
        return {"clinic_id": owner}, "missing_clinic"
    if clinic:
        return {"owner_user_id": clinic}, "missing_owner"
    return None, "quarantine_no_tenant"


def user_repair(doc: dict):
    if doc.get("role", "doctor") == "doctor":
        updates = {}
        if doc.get("clinic_id") != doc["user_id"]:
            updates["clinic_id"] = doc["user_id"]
        if doc.get("owner_user_id") != doc["user_id"]:
            updates["owner_user_id"] = doc["user_id"]
        return (updates or None), ("doctor_fixed" if updates else "ok")
    return tenant_repair(doc)


async def _repair_collection(col, apply: bool, repair=tenant_repair) -> dict:
    counts = {}
    async for doc in col.find({}, {"_id": 1, "clinic_id": 1,
                                   "owner_user_id": 1, "role": 1, "user_id": 1}):
        updates, category = repair(doc)
        counts[category] = counts.get(category, 0) + 1
        if apply and updates:
            await col.update_one({"_id": doc["_id"]}, {"$set": updates})
    return counts


async def main(apply: bool):
    db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.getenv("DB_NAME", "fono_db")]
    total_quarantine = 0
    for name in COLLECTIONS:
        counts = await _repair_collection(db[name], apply)
        total_quarantine += counts.get("quarantine_no_tenant", 0)
        interesting = {k: v for k, v in counts.items() if k != "ok"}
        print(f"{name}: {counts.get('ok', 0)} ok"
              + (f", reparos={interesting}" if interesting else ""))
    counts = await _repair_collection(db.users, apply, repair=user_repair)
    print(f"users: {counts}")
    if total_quarantine:
        print(f"⚠️ QUARENTENA: {total_quarantine} documento(s) sem tenant — "
              "invisíveis para todas as clínicas até atribuição manual.")
    if apply:
        for name in COLLECTIONS:
            await db[name].create_index([("clinic_id", 1), ("owner_user_id", 1)])
        await db.patients.create_index([("clinic_id", 1), ("patient_id", 1)], unique=True)
        await db.patients.create_index([("clinic_id", 1), ("status", 1)])
        await db.users.create_index([("email", 1)], unique=True)
        await db.user_sessions.create_index([("session_token_hash", 1)])
        await db.user_sessions.create_index([("expires_at", 1)], expireAfterSeconds=0)
        await db.login_attempts.create_index([("created_at", 1)], expireAfterSeconds=3600)
        print("Índices criados.")
    print("APLICADO" if apply else "DRY-RUN (use --apply depois do backup)")


if __name__ == "__main__":
    asyncio.run(main("--apply" in sys.argv))
