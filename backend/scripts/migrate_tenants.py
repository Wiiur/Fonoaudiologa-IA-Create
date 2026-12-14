"""Migração: carimba clinic_id em documentos legados e cria índices.

Uso: MONGO_URL=... DB_NAME=fono_db python scripts/migrate_tenants.py [--apply]
Sem --apply roda em dry-run (só conta). Idempotente.
"""
import asyncio, os, sys
from motor.motor_asyncio import AsyncIOMotorClient

COLLECTIONS = ["patients", "appointments", "activities", "folders", "attachments",
               "reports", "protocols", "records", "voice_analyses", "voice_challenges",
               "packages", "charges", "expenses", "withdrawals", "covenants", "nfse",
               "financial_vault", "team", "templates", "settings", "audit_logs",
               "copilot_messages", "patient_invites", "patient_records"]

async def main(apply: bool):
    db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.getenv("DB_NAME", "fono_db")]
    for name in COLLECTIONS:
        col = db[name]
        missing = await col.count_documents(
            {"clinic_id": {"$exists": False}, "owner_user_id": {"$exists": True}})
        print(f"{name}: {missing} docs legados sem clinic_id")
        if apply and missing:
            async for doc in col.find(
                    {"clinic_id": {"$exists": False}, "owner_user_id": {"$exists": True}},
                    {"_id": 1, "owner_user_id": 1}):
                await col.update_one({"_id": doc["_id"]},
                                     {"$set": {"clinic_id": doc["owner_user_id"]}})
    # usuários titulares: clinic_id = user_id; pacientes herdam do paciente vinculado
    async for u in db.users.find({"clinic_id": {"$exists": False}}):
        clinic = u.get("owner_user_id") or u["user_id"]
        print(f"users: {u.get('email')} -> clinic {clinic}")
        if apply:
            await db.users.update_one({"_id": u["_id"]}, {"$set": {"clinic_id": clinic}})
    if apply:
        for name in COLLECTIONS:
            await db[name].create_index([("clinic_id", 1)])
        await db.patients.create_index([("clinic_id", 1), ("patient_id", 1)], unique=True)
        await db.users.create_index([("email", 1)], unique=True)
        await db.user_sessions.create_index([("session_token_hash", 1)])
        await db.user_sessions.create_index([("expires_at", 1)], expireAfterSeconds=0)
        await db.login_attempts.create_index([("created_at", 1)], expireAfterSeconds=3600)
        print("Índices criados.")
    print("APLICADO" if apply else "DRY-RUN (use --apply)")

if __name__ == "__main__":
    asyncio.run(main("--apply" in sys.argv))
