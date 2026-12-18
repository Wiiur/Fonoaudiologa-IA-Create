"""Workstream D: documentos CFFa 645, recuperação de senha e exportação.

- Documentos: declaração/atestado/relatório/parecer/laudo gerados dos dados
  do prontuário, com destinatário/finalidade, CID/CIF só com preenchimento
  explícito + consentimento, assinatura em branco (sem assinatura eletrônica
  simulada) e entrega registrada.
- Senha: token aleatório guardado só como hash, expira em 60 min, uso único,
  sessões revogadas após a troca. E-mail via SMTP configurável por env; sem
  SMTP o sistema diz honestamente que o envio NÃO está configurado — nunca
  afirma que um e-mail foi enviado.
- Exportação JSON por paciente e por clínica, autenticada, escopada por
  clínica (tenant_filter) e registrada em auditoria. Segredos (senhas,
  tokens, chaves) nunca são exportados.

Usa ``core.db`` dinamicamente para os testes poderem trocar o banco.
"""
import asyncio
import json
import logging
import os
import re
import secrets
import smtplib
import uuid
from datetime import datetime, timezone, timedelta, date
from email.message import EmailMessage
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

import core
from core import (
    User, get_current_user, hash_password, hash_token, email_query,
    tenant_id, tenant_filter, stamp_tenant, require_roles,
    log_audit_access, verify_patient_ownership,
)
from clinical_documents import (
    DOCUMENT_TYPES, build_document_sections, sections_to_text,
    sections_to_html, sections_to_pdf, validate_document_request,
)

logger = logging.getLogger(__name__)
docs_router = APIRouter()

# Ações de auditoria novas (log_audit_access traduz ou usa o código cru).
# ============================================================
# 1. DOCUMENTOS CFFa 645
# ============================================================
class ClinicalDocumentCreate(BaseModel):
    patient_id: str
    document_type: str
    recipient: str
    purpose: str
    body: Optional[str] = None
    reason: Optional[str] = None          # atestado
    rest_days: Optional[int] = Field(default=None, ge=0, le=365)
    start_date: Optional[str] = None      # atestado
    period_start: Optional[str] = None
    period_end: Optional[str] = None
    city: Optional[str] = None
    cid: Optional[str] = None
    cif: Optional[str] = None
    include_codes_consent: bool = False


class DeliveryRecord(BaseModel):
    channel: str  # presencial | email | whatsapp | portal | outro
    recipient_name: Optional[str] = None
    notes: Optional[str] = None


def _in_period(value, start, end) -> bool:
    text = str(value or "")[:10]
    if start and text and text < str(start)[:10]:
        return False
    if end and text and text > str(end)[:10]:
        return False
    return True


@docs_router.get("/documents/types")
async def document_types(user: User = Depends(get_current_user)):
    require_roles(user, "doctor")
    return {"types": [{"key": k, "label": v} for k, v in DOCUMENT_TYPES.items()]}


@docs_router.post("/documents")
async def create_clinical_document(payload: ClinicalDocumentCreate,
                                   user: User = Depends(get_current_user)):
    require_roles(user, "doctor")
    data = payload.model_dump()
    try:
        validate_document_request(data)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    patient = await verify_patient_ownership(payload.patient_id, user)

    records = await core.db.records.find(
        tenant_filter(user, {"patient_id": payload.patient_id}), {"_id": 0}
    ).sort("session_date", 1).to_list(1000)
    appointments = await core.db.appointments.find(
        tenant_filter(user, {"patient_id": payload.patient_id}), {"_id": 0}
    ).sort("start", 1).to_list(1000)
    protocols = await core.db.protocols.find(
        tenant_filter(user, {"patient_id": payload.patient_id}), {"_id": 0}
    ).to_list(100)
    activities = await core.db.activities.find(
        tenant_filter(user, {"patient_id": payload.patient_id}), {"_id": 0}
    ).to_list(500)
    records = [r for r in records
               if _in_period(r.get("session_date"), payload.period_start, payload.period_end)]
    appointments = [a for a in appointments
                    if _in_period(a.get("start"), payload.period_start, payload.period_end)]

    professional = {
        "name": user.professional_name or user.name,
        "crfa_number": user.crfa_number,
        "crfa_state": user.crfa_state,
    }
    sections = build_document_sections(
        data, patient, professional, records, appointments, protocols, activities)
    now = datetime.now(timezone.utc)
    doc = {
        "document_id": f"doc_{uuid.uuid4().hex[:12]}",
        "patient_id": payload.patient_id,
        "patient_name": patient.get("name"),
        "document_type": payload.document_type,
        "title": DOCUMENT_TYPES[payload.document_type],
        "recipient": payload.recipient.strip(),
        "purpose": payload.purpose.strip(),
        "period_start": payload.period_start,
        "period_end": payload.period_end,
        # Códigos só são gravados quando o consentimento foi marcado.
        "cid": payload.cid.strip() if (payload.cid and payload.include_codes_consent) else None,
        "cif": payload.cif.strip() if (payload.cif and payload.include_codes_consent) else None,
        "include_codes_consent": bool(payload.include_codes_consent),
        "sections": [{"title": t, "paragraphs": p} for t, p in sections],
        "content_text": sections_to_text(sections),
        "signature_status": "unsigned_placeholder",
        "deliveries": [],
        "created_by": user.user_id,
        "created_at": now.isoformat(),
    }
    stamp_tenant(doc, user)
    await core.db.clinical_documents.insert_one(doc)
    doc.pop("_id", None)
    await log_audit_access(
        user, "GEROU_DOCUMENTO_CFFA", patient.get("name", payload.patient_id),
        custom_description=(
            f"Gerou {doc['title'].lower()} para {patient.get('name', 'paciente')} "
            f"(destinatário: {doc['recipient']}; finalidade: {doc['purpose']}). "
            "Documento sem assinatura eletrônica (espaço de assinatura em branco)."))
    warnings = []
    if not user.crfa_number:
        warnings.append("CRFa não cadastrado no perfil: o documento saiu com "
                        "marcador para preencher antes de assinar.")
    return {**doc, "warnings": warnings}


async def _get_document(document_id: str, user: User) -> dict:
    doc = await core.db.clinical_documents.find_one(
        tenant_filter(user, {"document_id": document_id}), {"_id": 0})
    if not doc:
        raise HTTPException(status_code=404, detail="Documento não encontrado.")
    return doc


@docs_router.get("/documents")
async def list_clinical_documents(patient_id: Optional[str] = None,
                                  user: User = Depends(get_current_user)):
    require_roles(user, "doctor")
    if patient_id:
        await verify_patient_ownership(patient_id, user)
    q = tenant_filter(user, {"patient_id": patient_id} if patient_id else None)
    docs = await core.db.clinical_documents.find(q, {"_id": 0}).sort(
        "created_at", -1).to_list(200)
    return docs


@docs_router.get("/documents/{document_id}")
async def get_clinical_document(document_id: str,
                                user: User = Depends(get_current_user)):
    require_roles(user, "doctor")
    return await _get_document(document_id, user)


@docs_router.get("/documents/{document_id}/pdf")
async def download_clinical_document_pdf(document_id: str,
                                         user: User = Depends(get_current_user)):
    require_roles(user, "doctor")
    doc = await _get_document(document_id, user)
    sections = [(s["title"], s["paragraphs"]) for s in doc.get("sections", [])]
    pdf = sections_to_pdf(sections)
    safe = re.sub(r"[^A-Za-z0-9_]+", "_",
                  f"{doc['document_type']}_{doc.get('patient_name') or 'paciente'}")
    await log_audit_access(
        user, "BAIXOU_DOCUMENTO_CFFA", doc.get("patient_name") or doc["patient_id"],
        custom_description=f"Baixou em PDF o documento {doc['title']} de "
                           f"{doc.get('patient_name', 'paciente')}.")
    return Response(content=pdf, media_type="application/pdf", headers={
        "Content-Disposition": f"attachment; filename={safe}.pdf"})


@docs_router.get("/documents/{document_id}/html")
async def printable_clinical_document(document_id: str,
                                      user: User = Depends(get_current_user)):
    require_roles(user, "doctor")
    doc = await _get_document(document_id, user)
    sections = [(s["title"], s["paragraphs"]) for s in doc.get("sections", [])]
    return Response(content=sections_to_html(sections, doc["title"]),
                    media_type="text/html; charset=utf-8")


@docs_router.post("/documents/{document_id}/delivery")
async def record_document_delivery(document_id: str, payload: DeliveryRecord,
                                   user: User = Depends(get_current_user)):
    require_roles(user, "doctor")
    if payload.channel not in {"presencial", "email", "whatsapp", "portal", "outro"}:
        raise HTTPException(status_code=422, detail="Canal de entrega inválido.")
    doc = await _get_document(document_id, user)
    delivery = {
        "channel": payload.channel,
        "recipient_name": (payload.recipient_name or doc.get("recipient") or "").strip(),
        "notes": (payload.notes or "").strip() or None,
        "delivered_at": datetime.now(timezone.utc).isoformat(),
        "recorded_by": user.user_id,
        "recorded_by_name": user.professional_name or user.name,
    }
    await core.db.clinical_documents.update_one(
        tenant_filter(user, {"document_id": document_id}),
        {"$push": {"deliveries": delivery}})
    await log_audit_access(
        user, "ENTREGOU_DOCUMENTO_CFFA", doc.get("patient_name") or doc["patient_id"],
        custom_description=(
            f"Registrou a entrega de {doc['title'].lower()} de "
            f"{doc.get('patient_name', 'paciente')} via {payload.channel} "
            f"para {delivery['recipient_name']}."))
    updated = await _get_document(document_id, user)
    return {"ok": True, "deliveries": updated.get("deliveries", [])}


# ============================================================
# 2. RECUPERAÇÃO DE SENHA (token hasheado, expirável, uso único)
# ============================================================
RESET_TOKEN_TTL_MINUTES = 60


def smtp_config() -> Optional[dict]:
    """Config SMTP por env. Sem SMTP_HOST/SMTP_FROM, e-mail está desligado."""
    host = os.getenv("SMTP_HOST", "").strip()
    sender = os.getenv("SMTP_FROM", "").strip()
    if not host or not sender:
        return None
    return {
        "host": host,
        "port": int(os.getenv("SMTP_PORT", "587") or "587"),
        "username": os.getenv("SMTP_USERNAME", "").strip(),
        "password": os.getenv("SMTP_PASSWORD", ""),
        "from": sender,
        "use_tls": os.getenv("SMTP_USE_TLS", "true").lower() != "false",
    }


def _send_email_sync(cfg: dict, to: str, subject: str, body: str) -> None:
    msg = EmailMessage()
    msg["From"] = cfg["from"]
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    with smtplib.SMTP(cfg["host"], cfg["port"], timeout=20) as server:
        if cfg["use_tls"]:
            server.starttls()
        if cfg["username"]:
            server.login(cfg["username"], cfg["password"])
        server.send_message(msg)


async def send_email(to: str, subject: str, body: str) -> dict:
    """Abstração de envio. Nunca finge envio: retorna o status real.

    status: "sent" | "not_configured" | "failed".
    """
    cfg = smtp_config()
    if cfg is None:
        logger.warning(
            "E-mail NÃO enviado para %s: SMTP não configurado "
            "(defina SMTP_HOST/SMTP_FROM). Assunto: %s", to, subject)
        return {"status": "not_configured",
                "detail": "Envio de e-mail não configurado no servidor (SMTP)."}
    try:
        await asyncio.to_thread(_send_email_sync, cfg, to, subject, body)
        return {"status": "sent", "detail": "E-mail enviado via SMTP."}
    except Exception as exc:  # falha real de SMTP: reportar, não mascarar
        logger.error("Falha ao enviar e-mail para %s: %s", to, exc)
        return {"status": "failed", "detail": f"Falha no envio SMTP: {exc}"}


class PasswordResetRequest(BaseModel):
    email: str


class PasswordResetConfirm(BaseModel):
    token: str
    new_password: str


@docs_router.get("/auth/password-reset/status")
async def password_reset_status():
    """A UI usa isto para avisar honestamente se o e-mail está configurado."""
    return {"email_configured": smtp_config() is not None,
            "token_ttl_minutes": RESET_TOKEN_TTL_MINUTES}


async def _find_account(email: str):
    """Conta com login por e-mail/senha: titular/paciente (users) ou equipe."""
    user_doc = await core.db.users.find_one({"email": email_query(email)})
    if user_doc and user_doc.get("status") != "blocked":
        return "users", user_doc["user_id"], user_doc
    member = await core.db.team.find_one({"email": email_query(email)})
    if member and member.get("status") == "Ativo":
        return "team", member["id"], member
    return None, None, None


@docs_router.post("/auth/password-reset/request")
async def request_password_reset(payload: PasswordResetRequest, request: Request):
    email = payload.email.strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise HTTPException(status_code=422, detail="E-mail inválido.")
    # Rate limit por IP+e-mail (não revela se a conta existe).
    ip = request.client.host if request.client else "unknown"
    since = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    attempts = await core.db.password_reset_attempts.count_documents(
        {"key": f"{ip}:{email}", "created_at": {"$gte": since}})
    if attempts >= 5:
        raise HTTPException(status_code=429,
                            detail="Muitas solicitações. Aguarde uma hora.")
    await core.db.password_reset_attempts.insert_one(
        {"key": f"{ip}:{email}",
         "created_at": datetime.now(timezone.utc).isoformat()})

    collection, account_id, account = await _find_account(email)
    delivery = {"status": "not_configured" if smtp_config() is None else "configured"}
    if account is not None:
        # Invalida tokens anteriores ainda não usados desta conta.
        await core.db.password_reset_tokens.update_many(
            {"account_id": account_id, "used_at": None},
            {"$set": {"used_at": datetime.now(timezone.utc).isoformat(),
                      "superseded": True}})
        token = secrets.token_urlsafe(32)
        await core.db.password_reset_tokens.insert_one({
            "token_hash": hash_token(token),
            "account_collection": collection,
            "account_id": account_id,
            "email": email,
            "expires_at": (datetime.now(timezone.utc)
                           + timedelta(minutes=RESET_TOKEN_TTL_MINUTES)).isoformat(),
            "used_at": None,
            "created_at": datetime.now(timezone.utc).isoformat(),
        })
        frontend = os.getenv("FRONTEND_URL", "http://localhost:3000").rstrip("/")
        link = f"{frontend}/reset-password?token={token}"
        result = await send_email(
            email,
            "VoxIntelligence — redefinição de senha",
            "Olá,\n\nRecebemos um pedido para redefinir a senha da sua conta "
            f"no VoxIntelligence.\n\nAbra o link abaixo em até "
            f"{RESET_TOKEN_TTL_MINUTES} minutos (uso único):\n{link}\n\n"
            "Se você não pediu isso, ignore este e-mail; sua senha continua "
            "a mesma.\n")
        # Status interno real fica no log/auditoria; a resposta pública é
        # genérica para não revelar se o e-mail tem conta.
        logger.info("Password reset para %s: entrega=%s", email, result["status"])
        if result["status"] == "failed":
            delivery = {"status": "failed"}
    if delivery["status"] == "not_configured":
        message = ("O envio de e-mail ainda não está configurado neste "
                   "servidor, então nenhum link foi enviado. Fale com o "
                   "suporte da clínica para recuperar o acesso.")
    elif delivery["status"] == "failed":
        message = ("Não foi possível enviar o e-mail agora. Tente novamente "
                   "em alguns minutos ou fale com o suporte.")
    else:
        message = ("Se houver uma conta com este e-mail, enviamos um link de "
                   f"redefinição válido por {RESET_TOKEN_TTL_MINUTES} minutos.")
    return {"ok": True, "email_delivery": delivery["status"], "message": message}


@docs_router.post("/auth/password-reset/confirm")
async def confirm_password_reset(payload: PasswordResetConfirm):
    if len(payload.new_password or "") < 8:
        raise HTTPException(status_code=422,
                            detail="A nova senha deve ter pelo menos 8 caracteres.")
    now = datetime.now(timezone.utc)
    token_hash = hash_token(payload.token.strip())
    doc = await core.db.password_reset_tokens.find_one({"token_hash": token_hash})
    invalid = HTTPException(
        status_code=400,
        detail="Link inválido, expirado ou já utilizado. Solicite um novo.")
    if not doc or doc.get("used_at"):
        raise invalid
    try:
        expires = datetime.fromisoformat(str(doc["expires_at"]).replace("Z", "+00:00"))
    except (KeyError, ValueError):
        raise invalid
    if expires <= now:
        raise invalid
    # Reivindica o token de forma atômica (uso único mesmo sob concorrência).
    claimed = await core.db.password_reset_tokens.update_one(
        {"token_hash": token_hash, "used_at": None},
        {"$set": {"used_at": now.isoformat()}})
    if claimed.modified_count == 0:
        raise invalid

    collection = core.db[doc["account_collection"]]
    id_field = "user_id" if doc["account_collection"] == "users" else "id"
    result = await collection.update_one(
        {id_field: doc["account_id"]},
        {"$set": {"password_hash": hash_password(payload.new_password)},
         "$unset": {"password": ""}})
    if result.matched_count == 0:
        raise invalid
    # Troca de senha revoga todas as sessões existentes da conta.
    await core.db.user_sessions.delete_many({"user_id": doc["account_id"]})
    await log_audit_access(
        doc.get("email", ""), "REDEFINIU_SENHA",
        custom_description="Redefiniu a senha pelo link de recuperação e "
                           "todas as sessões anteriores foram encerradas.")
    return {"ok": True, "message": "Senha redefinida. Faça login com a nova senha."}


# ============================================================
# 3. EXPORTAÇÃO JSON (paciente e clínica) — auditada e escopada
# ============================================================
# Coleções ligadas a um paciente (patient_id) exportáveis.
PATIENT_COLLECTIONS = [
    "records", "appointments", "activities", "protocols", "reports",
    "attachments", "folders", "voice_analyses", "voice_challenges",
    "clinical_documents", "patient_records", "packages", "charges",
]
# Coleções da clínica inteira (tenant) exportáveis.
CLINIC_COLLECTIONS = PATIENT_COLLECTIONS + [
    "patients", "templates", "expenses", "withdrawals", "covenants",
    "nfse", "settings", "financial_vault", "audit_logs",
]
# Chaves que nunca saem numa exportação (segredos/credenciais/caminhos internos).
_SECRET_KEY_RE = re.compile(
    r"(password|token|secret|api_?key|google_sub|storage_key|file_path|"
    r"card_number|cvv|note_enc|asaas.*key)", re.IGNORECASE)


def sanitize_for_export(value):
    """Remove segredos recursivamente e converte tipos não-JSON."""
    if isinstance(value, dict):
        return {k: sanitize_for_export(v) for k, v in value.items()
                if k != "_id" and not _SECRET_KEY_RE.search(str(k))}
    if isinstance(value, (list, tuple)):
        return [sanitize_for_export(v) for v in value]
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


async def _export_collection(name: str, query: dict, limit: int = 10000) -> list:
    docs = await core.db[name].find(query, {"_id": 0}).to_list(limit)
    return [sanitize_for_export(d) for d in docs]


def _json_download(payload: dict, filename: str) -> Response:
    return Response(
        content=json.dumps(payload, ensure_ascii=False, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": f"attachment; filename={filename}"})


_EXPORT_NOTES = [
    "Anexos e áudios são exportados apenas como metadados (nome/tipo/data); "
    "os arquivos binários devem ser baixados pela rota autenticada de anexos.",
    "Notas privadas criptografadas, mensagens do copiloto, sessões, tokens e "
    "senhas não são exportados.",
    "Guarda do prontuário: ver docs/RETENTION-POLICY.md (20 anos).",
]


@docs_router.get("/export/patients/{patient_id}")
async def export_patient(patient_id: str, user: User = Depends(get_current_user)):
    require_roles(user, "doctor")
    patient = await verify_patient_ownership(patient_id, user)
    data = {"patient": sanitize_for_export(
        {k: v for k, v in patient.items() if k != "_id"})}
    counts = {}
    for name in PATIENT_COLLECTIONS:
        rows = await _export_collection(
            name, tenant_filter(user, {"patient_id": patient_id}))
        data[name] = rows
        counts[name] = len(rows)
    payload = {
        "export_type": "patient",
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "exported_by": user.email,
        "clinic_id": tenant_id(user),
        "patient_id": patient_id,
        "counts": counts,
        "notes": _EXPORT_NOTES,
        "data": data,
    }
    await log_audit_access(
        user, "EXPORTOU_PRONTUARIO", patient.get("name", patient_id),
        custom_description=f"Exportou em JSON o prontuário completo de "
                           f"{patient.get('name', 'paciente')} "
                           f"({sum(counts.values())} registros).")
    safe = re.sub(r"[^A-Za-z0-9_]+", "_", patient.get("name") or patient_id)
    return _json_download(payload, f"prontuario_{safe}.json")


@docs_router.get("/export/clinic")
async def export_clinic(user: User = Depends(get_current_user)):
    require_roles(user, "doctor")
    tid = tenant_id(user)
    data, counts = {}, {}
    for name in CLINIC_COLLECTIONS:
        rows = await _export_collection(name, tenant_filter(user))
        data[name] = rows
        counts[name] = len(rows)
    # Contas da clínica (titular + equipe + pacientes vinculados), sem segredos.
    # Fail-closed igual ao tenant_filter: conta com clinic_id de uma clínica
    # e owner_user_id de outra NÃO entra na exportação de nenhuma das duas.
    users = await core.db.users.find(tenant_filter(user), {"_id": 0}).to_list(1000)
    titular = await core.db.users.find_one({"user_id": tid}, {"_id": 0})
    if titular and all(u.get("user_id") != tid for u in users):
        users.append(titular)
    team = await core.db.team.find(tenant_filter(user), {"_id": 0}).to_list(1000)
    data["users"] = [sanitize_for_export(u) for u in users]
    data["team"] = [sanitize_for_export(t) for t in team]
    counts["users"], counts["team"] = len(users), len(team)
    payload = {
        "export_type": "clinic",
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "exported_by": user.email,
        "clinic_id": tid,
        "counts": counts,
        "notes": _EXPORT_NOTES,
        "data": data,
    }
    await log_audit_access(
        user, "EXPORTOU_CLINICA", "SISTEMA",
        custom_description=f"Exportou em JSON todos os dados da clínica "
                           f"({sum(counts.values())} registros).")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    return _json_download(payload, f"exportacao_clinica_{stamp}.json")
