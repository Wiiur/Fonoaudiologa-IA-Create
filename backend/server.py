import base64
import os
import io
import re
import json
import uuid
import shutil
import smtplib
import logging
import tempfile
import traceback
import subprocess
from uuid import uuid4
from datetime import datetime, timezone, timedelta, date
from typing import List, Optional, Literal, Dict, Any
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from bson.objectid import ObjectId

import httpx
import numpy as np
import parselmouth
from parselmouth.praat import call
from openai import AsyncOpenAI
from google import genai

from fastapi import FastAPI, APIRouter, HTTPException, Request, Response, Depends, Cookie, Header, UploadFile, BackgroundTasks, File, Form
from fastapi.responses import StreamingResponse, FileResponse, RedirectResponse
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from pydantic import BaseModel, Field, field_validator

from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet

# Importa módulos locais do projeto
from storage import get_storage
from voice_analysis import build_clinical_prompt, analyze_challenge
from core import (
    db, client, User, get_current_user, anonymize_text,
    log_audit_access, verify_patient_ownership, fetch_formatted_audit_logs,
    OPENROUTER_API_KEY, GEMINI_API_KEY, ANTHROPIC_API_KEY,
    ADMIN_SECRET_KEY, ALLOW_DEV_BYPASS, hash_password, verify_password,
    password_needs_rehash, hash_token, new_session_token, email_query,
    tenant_id, tenant_filter, stamp_tenant, require_roles, IS_DEV, BRT_TZ, TRADUCAO_LOGS,
    has_permission, require_permission, require_any_permission, require_doctor,
    encrypt_secret, decrypt_secret
)
from finance_routes import finance_router
from clinical_routes import clinical_router
from report_routes import report_router
from docs_routes import docs_router
from version import APP_VERSION, IS_BETA, BETA_LABEL
from google_oauth import (
    GoogleOAuthError, google_config, frontend_url, safe_next, make_pkce,
    build_authorize_url, exchange_code, verify_id_token, fetch_userinfo,
)
import secrets as _secrets
from urllib.parse import urlparse as _urlparse, parse_qs as _parse_qs
from calculations import qvv_scores, evolution as calc_evolution_fn
from copilot_guardrails import COPILOT_SYSTEM, REFUSAL, EMERGENCY_NOTICE, check_request, external_ai_enabled, age_band
from ai_providers import ai_complete, provider_chain
from patient_ficha import normalize_patient_write, patient_view, derived_age

# ==========================================
# 1. INICIALIZAÇÃO DO FASTAPI E ARQUIVOS ESTÁTICOS
# ==========================================
app = FastAPI(title="VoxIntelligence API", version=APP_VERSION, docs_url="/api/docs" if IS_DEV else None, redoc_url=None, openapi_url="/api/openapi.json" if IS_DEV else None)
api_router = APIRouter(prefix="/api")

# Conecta todas as rotas financeiras/Asaas ao api_router
api_router.include_router(finance_router)
# Consentimentos, plano terapêutico e anamnese por área (P0.2/P0.6/P0.7)
api_router.include_router(clinical_router)
# Documentos CFFa 645, recuperação de senha e exportação JSON
api_router.include_router(docs_router)
# Relatórios: correção de texto, rascunho do prontuário, ciclo de vida
# (rascunho/revisado/finalizado/adendo) e exportação PDF
api_router.include_router(report_router)

# Uploads NÃO são servidos publicamente: download só via rota autenticada
# e escopada por clínica (ver /attachments/{id}/download).
os.makedirs("uploads", exist_ok=True)

class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(self), geolocation=()")
        if not IS_DEV:
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        return response

app.add_middleware(SecurityHeadersMiddleware)

def set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key="session_token", value=token, httponly=True,
        secure=not IS_DEV, samesite="none" if not IS_DEV else "lax",
        path="/", max_age=7 * 24 * 60 * 60,
    )

async def persist_session(user_id: str, token: str) -> None:
    await db.user_sessions.insert_one({
        "user_id": user_id,
        "session_token_hash": hash_token(token),
        "expires_at": (datetime.now(timezone.utc) + timedelta(days=7)).isoformat(),
        "created_at": datetime.now(timezone.utc).isoformat(),
    })

async def check_login_rate_limit(request: Request, email: str) -> None:
    ip = request.client.host if request.client else "unknown"
    since = (datetime.now(timezone.utc) - timedelta(minutes=15)).isoformat()
    attempts = await db.login_attempts.count_documents(
        {"key": f"{ip}:{email}", "created_at": {"$gte": since}})
    if attempts >= 10:
        raise HTTPException(status_code=429, detail="Muitas tentativas. Aguarde 15 minutos.")

async def record_login_failure(request: Request, email: str) -> None:
    ip = request.client.host if request.client else "unknown"
    await db.login_attempts.insert_one(
        {"key": f"{ip}:{email}", "created_at": datetime.now(timezone.utc).isoformat()})


logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


# ==========================================
# 2. MODELOS CLÍNICOS E DE GESTÃO
# ==========================================
class RoleSelect(BaseModel):
    role: Literal["doctor", "secretary"]
    crfa_number: Optional[str] = None
    crfa_state: Optional[str] = None
    professional_name: Optional[str] = None

class ProfileUpdate(BaseModel):
    crfa_number: Optional[str] = None
    crfa_state: Optional[str] = None
    professional_name: Optional[str] = None

class ResponsibleInfo(BaseModel):
    name: Optional[str] = None
    relationship: Optional[str] = None
    cpf: Optional[str] = None

class Patient(BaseModel):
    patient_id: str = Field(default_factory=lambda: f"pat_{uuid.uuid4().hex[:12]}")
    owner_user_id: str
    clinic_id: Optional[str] = None
    linked_user_id: Optional[str] = None
    photo_url: Optional[str] = None
    name: str
    birth_date: Optional[str] = None
    rg_cpf: Optional[str] = None
    biological_sex: Optional[Literal["masculino", "feminino"]] = None
    gender_identity: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    responsible: Optional[ResponsibleInfo] = None
    profession_vocal_demand: Optional[str] = None
    chief_complaint: Optional[str] = None
    otorrhoea_diagnosis: Optional[str] = None
    interests: Optional[str] = None
    status: Literal["active", "inactive", "discharged"] = "active"
    last_session_at: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class PatientCreate(BaseModel):
    photo_url: Optional[str] = None
    name: str
    birth_date: Optional[str] = None
    rg_cpf: Optional[str] = None
    biological_sex: Optional[Literal["masculino", "feminino"]] = None
    gender_identity: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    responsible: Optional[ResponsibleInfo] = None
    profession_vocal_demand: Optional[str] = None
    chief_complaint: Optional[str] = None
    otorrhoea_diagnosis: Optional[str] = None
    interests: Optional[str] = None
    # Legado aceito na entrada e normalizado/descartado (patient_ficha):
    # diagnosis->otorrhoea_diagnosis, gender->biological_sex, cpf->rg_cpf;
    # age/has_responsible são derivados; notes vive em private_notes.
    diagnosis: Optional[str] = None
    gender: Optional[str] = None
    cpf: Optional[str] = None
    age: Optional[int] = None
    has_responsible: Optional[bool] = None
    notes: Optional[str] = None
    # Confirmação explícita para cadastrar mesmo havendo paciente com o
    # mesmo CPF/e-mail na clínica (senão POST /patients responde 409).
    allow_duplicate: bool = False

    @field_validator("biological_sex", mode="before")
    @classmethod
    def _empty_sex_is_none(cls, v):
        return v or None

class Appointment(BaseModel):
    appointment_id: str = Field(default_factory=lambda: f"apt_{uuid.uuid4().hex[:12]}")
    owner_user_id: str
    clinic_id: Optional[str] = None
    patient_id: str
    patient_name: str
    start: str
    end: str
    mode: Literal["clinic", "telehealth"] = "clinic"
    status: Literal["scheduled", "done", "cancelled", "no_show"] = "scheduled"
    notes: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class AppointmentCreate(BaseModel):
    patient_id: Optional[str] = None
    title: Optional[str] = "Sessão Fono"
    start: str
    end: str
    mode: Literal["clinic", "telehealth"] = "clinic"
    type: Optional[str] = "paciente"
    room: Optional[str] = "sala_1"
    # Profissional responsável; vazio = titular da clínica (tenant).
    # Usado na checagem de conflito de agenda (profissional e sala).
    professional_id: Optional[str] = None
    recurrence: Optional[str] = "none"
    notes: Optional[str] = None

class SoapCreate(BaseModel):
    patient_id: str
    session_date: str
    attendance: str = "presente"
    absence_reason: Optional[str] = None
    subjective: str = ""
    objective: str = ""
    assessment: str = ""
    plan: str = ""

class ActivityCreate(BaseModel):
    patient_id: str
    title: str
    type: str
    description: str
    status: str = "in_progress"

class FolderCreate(BaseModel):
    patient_id: str
    name: str

class ProtocolUpdate(BaseModel):
    patient_id: str
    protocol_key: str
    answers: Dict[str, Any]
    summary: str
    tip: str
    score: float
    domains: Optional[Dict[str, Any]] = None
    date: str


# ==========================================
# 3. ROTAS DE AUTENTICAÇÃO E PERFIL
# ==========================================
@api_router.get("/")
async def root():
    return {"service": "VoxIntelligence", "status": "ok",
            "version": APP_VERSION, "beta": IS_BETA}


@api_router.get("/health")
@api_router.get("/version")
async def health_version():
    return {"service": "VoxIntelligence", "status": "ok",
            "version": APP_VERSION, "beta": IS_BETA,
            "channel": "closed-beta" if IS_BETA else "stable",
            "label": f"{BETA_LABEL} · v{APP_VERSION}" if IS_BETA else f"v{APP_VERSION}"}

class BetaDoctorCreate(BaseModel):
    name: str
    email: str
    password: str
    crfa_number: Optional[str] = "00000"
    crfa_state: Optional[str] = "SP"

@api_router.get("/auth/google/status")
async def google_oauth_status():
    """Frontend usa isto para habilitar/desabilitar honestamente o botão Google."""
    return {"enabled": google_config() is not None}


@api_router.get("/auth/google/start")
async def google_oauth_start(next: Optional[str] = None):
    cfg = google_config()
    if cfg is None:
        # Browser chega aqui por navegação: volta ao login com aviso honesto
        # (frontend já trata auth_error=google_disabled), sem JSON cru.
        return _google_error_redirect(safe_next(next), "google_disabled")
    state = _secrets.token_urlsafe(32)
    nonce = _secrets.token_urlsafe(32)
    verifier, challenge = make_pkce()
    await db.oauth_states.insert_one({
        "state_hash": hash_token(state),
        "code_verifier": verifier,
        "nonce": nonce,
        "next": safe_next(next),
        "expires_at": (datetime.now(timezone.utc) + timedelta(minutes=10)).isoformat(),
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    return RedirectResponse(build_authorize_url(cfg, state, nonce, challenge), status_code=302)


def _google_error_redirect(next_path: str, code: str) -> RedirectResponse:
    # Erros de convite voltam para a tela do convite; os demais, para o login.
    base = next_path if next_path.startswith("/portal/join") else "/login"
    sep = "&" if "?" in base else "?"
    return RedirectResponse(f"{frontend_url()}{base}{sep}auth_error={code}", status_code=302)


@api_router.get("/auth/google/callback")
async def google_oauth_callback(code: Optional[str] = None, state: Optional[str] = None,
                                error: Optional[str] = None):
    cfg = google_config()
    if cfg is None:
        return _google_error_redirect("/login", "google_disabled")
    if error or not code or not state:
        return _google_error_redirect("/login", "google_cancelled")
    # State de uso único (anti-CSRF), com PKCE verifier e nonce guardados server-side.
    state_doc = await db.oauth_states.find_one({"state_hash": hash_token(state)}, {"_id": 0})
    if state_doc:
        await db.oauth_states.delete_one({"state_hash": hash_token(state)})
    next_path = safe_next(state_doc.get("next") if state_doc else None)
    if not state_doc or state_doc.get("expires_at", "") < datetime.now(timezone.utc).isoformat():
        return _google_error_redirect(next_path, "google_state")
    try:
        tokens = await exchange_code(cfg, code, state_doc["code_verifier"])
        claims = await verify_id_token(cfg, tokens["id_token"], state_doc["nonce"])
        profile = await fetch_userinfo(tokens["access_token"], claims["sub"])
    except GoogleOAuthError as exc:
        return _google_error_redirect(next_path, exc.code)

    email = claims["email"]
    name = profile.get("name") or claims.get("name") or email
    picture = profile.get("picture") or claims.get("picture")
    existing = await db.users.find_one({"email": email_query(email)}, {"_id": 0})
    # Mesmo e-mail pode ser paciente em várias clínicas: vínculo automático
    # só quando é único e ativo; ambíguo/inativo exige convite da clínica.
    _matches = await db.patients.find({"email": email_query(email)}, {"_id": 0}).to_list(10)
    _active = [m for m in _matches if m.get("status", "active") == "active"]
    matching_patient = _active[0] if len(_active) == 1 else None

    # Convite do portal (?next=/portal/join?token=...) também autoriza o acesso,
    # desde que válido e emitido para este e-mail.
    invite = None
    if next_path.startswith("/portal/join"):
        invite_token = (_parse_qs(_urlparse(next_path).query).get("token") or [None])[0]
        if invite_token:
            candidate = await db.patient_invites.find_one(
                {"token": invite_token, "used": False}, {"_id": 0})
            if (candidate
                    and not (candidate.get("expires_at")
                             and candidate["expires_at"] < datetime.now(timezone.utc).isoformat())
                    and not (candidate.get("email")
                             and candidate["email"].strip().lower() != email)):
                invite = candidate

    if not existing and not matching_patient and not invite:
        return _google_error_redirect(next_path, "beta_not_invited")
    if existing and existing.get("status") == "blocked":
        return _google_error_redirect(next_path, "account_blocked")

    if existing:
        user_id = existing["user_id"]
        await db.users.update_one(
            {"user_id": user_id},
            {"$set": {"name": name, "picture": picture, "google_sub": claims["sub"]}},
        )
        role = existing.get("role", "doctor")
    else:
        user_id = f"user_{uuid.uuid4().hex[:12]}"
        source = invite or matching_patient
        role = "patient"
        await db.users.insert_one({
            "user_id": user_id,
            "email": email,
            "name": name,
            "picture": picture,
            "google_sub": claims["sub"],
            "role": role,
            "clinic_id": source.get("clinic_id") or source.get("owner_user_id"),
            "owner_user_id": source.get("owner_user_id"),
            "patient_id": source.get("patient_id"),
            "status": "active",
            "created_at": datetime.now(timezone.utc).isoformat(),
        })
        if matching_patient and not invite:
            await db.patients.update_one(
                {"patient_id": matching_patient["patient_id"]},
                {"$set": {"linked_user_id": user_id}},
            )

    if invite and role == "patient":
        await db.patients.update_one(
            {"patient_id": invite["patient_id"]}, {"$set": {"linked_user_id": user_id}})
        await db.users.update_one({"user_id": user_id}, {"$set": {
            "role": "patient", "patient_id": invite["patient_id"],
            "clinic_id": invite.get("clinic_id") or invite.get("owner_user_id"),
            "owner_user_id": invite.get("owner_user_id")}})
        await db.patient_invites.update_one({"token": invite["token"]}, {"$set": {"used": True}})
        next_path = "/portal"

    # Sessão própria da clínica (nunca reutilizamos tokens do Google).
    session_token = new_session_token()
    await persist_session(user_id, session_token)
    if next_path == "/dashboard" and role == "patient":
        next_path = "/portal"
    response = RedirectResponse(f"{frontend_url()}{next_path}", status_code=302)
    set_session_cookie(response, session_token)
    await log_audit_access(email, "LOGIN_SISTEMA",
        custom_description="Realizou login com Google e acessou o sistema.")
    return response


@api_router.post("/team/login")
async def login_team_or_beta_doctor(payload: dict, response: Response, request: Request):
    email = str(payload.get("email", "")).strip().lower()
    password = str(payload.get("password", ""))
    await check_login_rate_limit(request, email)

    beta_user = await db.users.find_one({"email": email_query(email)})
    if beta_user and (verify_password(password, beta_user.get("password_hash"))
                      or (beta_user.get("password") and password == beta_user["password"])):
        if beta_user.get("status") == "blocked":
            raise HTTPException(status_code=403, detail="Seu acesso ao Beta Fechado foi pausado.")
        if password_needs_rehash(beta_user.get("password_hash")) or beta_user.get("password"):
            await db.users.update_one(
                {"user_id": beta_user["user_id"]},
                {"$set": {"password_hash": hash_password(password)}, "$unset": {"password": ""}})
        session_token = new_session_token()
        await persist_session(beta_user["user_id"], session_token)
        set_session_cookie(response, session_token)
        beta_user.pop("_id", None); beta_user.pop("password_hash", None); beta_user.pop("password", None)
        await log_audit_access(email, "LOGIN_SISTEMA",
            custom_description="Realizou login e acessou o painel do sistema.")
        return {"status": "success", "user": beta_user, "session_token": session_token}

    member = await db.team.find_one({"email": email_query(email)})
    member_ok = member and (verify_password(password, member.get("password_hash"))
                            or (member.get("password") and password == member["password"]))
    if not member_ok:
        await record_login_failure(request, email)
        raise HTTPException(status_code=401, detail="Acesso negado: E-mail não autorizado no Beta ou senha incorreta.")
    if member.get("status") != "Ativo":
        raise HTTPException(status_code=403, detail="Esta conta ainda não foi ativada.")
    if password_needs_rehash(member.get("password_hash")) or member.get("password"):
        await db.team.update_one({"_id": member["_id"]},
            {"$set": {"password_hash": hash_password(password)}, "$unset": {"password": ""}})
    session_token = new_session_token()
    await persist_session(member["id"], session_token)
    set_session_cookie(response, session_token)
    member["_id"] = str(member["_id"]); member.pop("password", None); member.pop("password_hash", None)
    member.pop("invite_token", None)
    await log_audit_access(email, "LOGIN_SISTEMA",
        custom_description="Realizou login e acessou o painel do sistema.")
    return {"status": "success", "user": member, "session_token": session_token}


def verify_admin_key(x_admin_key: Optional[str] = Header(default=None)):
    import hmac as _hmac
    if not ADMIN_SECRET_KEY:
        raise HTTPException(status_code=503, detail="Rotas admin desabilitadas: ADMIN_SECRET_KEY não configurada.")
    if not x_admin_key or not _hmac.compare_digest(x_admin_key, ADMIN_SECRET_KEY):
        raise HTTPException(status_code=403, detail="Chave Mestra de Desenvolvedor inválida.")

@api_router.post("/admin/beta-doctors")
async def admin_create_beta_doctor(payload: BetaDoctorCreate, _: None = Depends(verify_admin_key)):
    email_clean = payload.email.strip().lower()
    existing = await db.users.find_one({"email": email_query(email_clean)})

    user_id = existing["user_id"] if existing else f"user_{uuid.uuid4().hex[:12]}"
    doc = {
        "clinic_id": user_id,
        "user_id": user_id,
        "email": email_clean,
        "name": payload.name.strip(),
        "professional_name": payload.name.strip(),
        "role": "doctor",
        "crfa_number": payload.crfa_number,
        "crfa_state": payload.crfa_state.upper(),
        "password_hash": hash_password(payload.password),
        "status": "active",
        "beta_tester": True,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.users.update_one({"user_id": user_id}, {"$set": doc}, upsert=True)
    return {"status": "success", "msg": f"Doutor(a) {payload.name} liberado(a) no Beta Fechado!", "user_id": user_id}

@api_router.get("/admin/beta-doctors")
async def admin_list_beta_doctors(_: None = Depends(verify_admin_key)):
    users = await db.users.find({"role": "doctor"}, {"_id": 0, "password_hash": 0, "password": 0}).to_list(200)
    return users

@api_router.delete("/admin/beta-doctors/{email}")
async def admin_revoke_beta_doctor(email: str, _: None = Depends(verify_admin_key)):
    target = await db.users.find_one({"email": email_query(email)}, {"user_id": 1})
    if not target:
        raise HTTPException(status_code=404, detail="E-mail não encontrado.")
    await db.users.update_one({"user_id": target["user_id"]}, {"$set": {"status": "blocked"}})
    await db.user_sessions.delete_many({"user_id": target["user_id"]})
    return {"status": "success", "msg": f"Acesso de {email} revogado imediatamente."}


@api_router.get("/auth/me")
async def auth_me(user: User = Depends(get_current_user)):
    return user.model_dump()

@api_router.post("/auth/logout")
async def logout(response: Response, session_token: Optional[str] = Cookie(default=None),
                 authorization: Optional[str] = Header(default=None)):
    token = session_token or (authorization.split(" ", 1)[1].strip()
                              if authorization and authorization.startswith("Bearer ") else None)
    if token:
        await db.user_sessions.delete_many(
            {"$or": [{"session_token_hash": hash_token(token)}, {"session_token": token}]})
    response.delete_cookie("session_token", path="/")
    return {"ok": True}

@api_router.patch("/auth/profile")
async def update_profile(payload: ProfileUpdate, user: User = Depends(get_current_user)):
    require_roles(user, "doctor", "unassigned")
    if not payload.crfa_number or not payload.crfa_state or not payload.professional_name:
        raise HTTPException(status_code=400, detail="All CRFa fields required")
    if not re.fullmatch(r"\d{1,6}", payload.crfa_number.strip()):
        raise HTTPException(status_code=400, detail="CRFa number must be 1-6 digits")
    await db.users.update_one(
        {"user_id": user.user_id},
        {"$set": {
            "crfa_number": payload.crfa_number.strip(),
            "crfa_state": payload.crfa_state.strip().upper(),
            "professional_name": payload.professional_name.strip(),
            "crfa_verification_status": "declared",
        }},
    )
    return await db.users.find_one({"user_id": user.user_id}, {"_id": 0, "password_hash": 0, "password": 0})

@api_router.post("/auth/role")
async def set_role(payload: RoleSelect, user: User = Depends(get_current_user)):
    # Só onboarding/titular define papel: paciente e equipe (secretária)
    # não podem se promover pela API.
    require_roles(user, "doctor", "unassigned")
    update = {"role": payload.role}
    if payload.role == "doctor":
        if not payload.crfa_number or not payload.crfa_state or not payload.professional_name:
            raise HTTPException(status_code=400, detail="CRFa number, state and professional name required for doctor")
        if not re.fullmatch(r"\d{1,6}", payload.crfa_number.strip()):
            raise HTTPException(status_code=400, detail="CRFa number must be 1-6 digits")
        update.update({
            "crfa_number": payload.crfa_number.strip(),
            "crfa_state": payload.crfa_state.strip().upper(),
            "professional_name": payload.professional_name.strip(),
        })
    await db.users.update_one({"user_id": user.user_id}, {"$set": update})
    return await db.users.find_one({"user_id": user.user_id}, {"_id": 0, "password_hash": 0, "password": 0})


# ==========================================
# 4. PACIENTES, AGENDA, SOAP, PASTAS E ANEXOS
# ==========================================

# Campos do prontuário dentro do cadastro do paciente: quem não tem a
# flag `clinical` (ex.: secretária só de agenda/financeiro) não os lê nem
# os grava pela API de pacientes.
CLINICAL_PATIENT_FIELDS = ("chief_complaint", "otorrhoea_diagnosis", "notes")

def _redact_patient(patient: dict, user: User) -> dict:
    # patient_view = fonte única (idade derivada, sem duplicatas legadas);
    # redação clínica por flag aplicada por cima.
    patient = patient_view(patient)
    patient.pop("_id", None)
    if not has_permission(user, "clinical"):
        for f in CLINICAL_PATIENT_FIELDS:
            patient.pop(f, None)
    return patient

def _only_digits(value) -> str:
    return re.sub(r"\D", "", str(value or ""))

def _patient_cpfs(patient: dict) -> set:
    """CPFs (11 dígitos) do paciente e do responsável legal."""
    cpfs = set()
    for raw in (patient.get("rg_cpf"), (patient.get("responsible") or {}).get("cpf")):
        digits = _only_digits(raw)
        if len(digits) == 11:
            cpfs.add(digits)
    return cpfs

async def _find_duplicate_patients(user: User, candidate: dict,
                                   exclude_patient_id: Optional[str] = None) -> list:
    """Pacientes da MESMA clínica com o mesmo CPF ou e-mail do candidato.

    Comparação em Python sobre os pacientes do tenant (escala de clínica):
    CPF só por dígitos (aceita formatado ou não) e e-mail case-insensitive.
    """
    cand_cpfs = _patient_cpfs(candidate)
    cand_email = str(candidate.get("email") or "").strip().lower()
    if not cand_cpfs and not cand_email:
        return []
    matches = []
    existing = await db.patients.find(tenant_filter(user), {"_id": 0}).to_list(2000)
    for other in existing:
        if exclude_patient_id and other.get("patient_id") == exclude_patient_id:
            continue
        matched_on = []
        if cand_cpfs and cand_cpfs & _patient_cpfs(other):
            matched_on.append("cpf")
        if cand_email and str(other.get("email") or "").strip().lower() == cand_email:
            matched_on.append("email")
        if matched_on:
            matches.append({"patient_id": other.get("patient_id"),
                            "name": other.get("name"), "matched_on": matched_on})
    return matches

def _duplicate_patient_409(matches: list) -> HTTPException:
    # Contrato: 409 + detail.code="duplicate_patient" + matches[].
    # Para cadastrar mesmo assim (ex.: irmãos com o mesmo e-mail do
    # responsável), reenviar com allow_duplicate=true.
    names = ", ".join(str(m.get("name") or m.get("patient_id")) for m in matches)
    return HTTPException(status_code=409, detail={
        "code": "duplicate_patient",
        "message": (f"Já existe paciente nesta clínica com o mesmo CPF ou "
                    f"e-mail: {names}. Verifique se não é cadastro duplicado."),
        "matches": matches,
        "hint": "Para cadastrar mesmo assim, reenvie com allow_duplicate=true.",
    })

def _parse_dt(value, field: str) -> datetime:
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (ValueError, TypeError):
        raise HTTPException(status_code=400,
                            detail=f"Data/hora inválida em '{field}': {value!r}. Use ISO 8601.")
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt

# Status que NÃO ocupam a agenda (não geram conflito).
_NON_BLOCKING_STATUSES = {"cancelled", "no_show"}

async def _check_appointment_conflicts(user: User, *, start: datetime, end: datetime,
                                       room: Optional[str], mode: Optional[str],
                                       professional_id: str,
                                       exclude_appointment_id: Optional[str] = None) -> list:
    """Conflitos de agenda dentro da clínica para o intervalo [start, end).

    Conflito = sobreposição de horário com agendamento não cancelado e
    (mesmo profissional OU mesma sala física). Teleatendimento não ocupa
    sala, mas ocupa o profissional. Agendamentos legados sem
    professional_id pertencem ao titular (tenant). Intervalos que só se
    encostam (fim == início do outro) NÃO conflitam.
    """
    if end <= start:
        raise HTTPException(status_code=400,
                            detail="Horário inválido: o fim deve ser depois do início.")
    conflicts = []
    existing = await db.appointments.find(tenant_filter(user), {"_id": 0}).to_list(2000)
    for other in existing:
        if exclude_appointment_id and other.get("appointment_id") == exclude_appointment_id:
            continue
        if str(other.get("status") or "scheduled").lower() in _NON_BLOCKING_STATUSES:
            continue
        try:
            o_start = _parse_dt(other.get("start"), "start")
            o_end = _parse_dt(other.get("end"), "end")
        except HTTPException:
            continue  # registro legado com data ilegível não bloqueia a agenda
        if not (start < o_end and o_start < end):
            continue
        same_professional = (other.get("professional_id") or tenant_id(user)) == professional_id
        same_room = (mode != "telehealth" and other.get("mode") != "telehealth"
                     and bool(room) and other.get("room") == room)
        if same_professional or same_room:
            conflicts.append({
                "appointment_id": other.get("appointment_id"),
                "patient_id": other.get("patient_id"),
                "patient_name": other.get("patient_name") or other.get("title"),
                "title": other.get("title"),
                "start": other.get("start"), "end": other.get("end"),
                "room": other.get("room"),
                "professional_id": other.get("professional_id") or tenant_id(user),
                "reason": "both" if (same_professional and same_room)
                          else ("professional" if same_professional else "room"),
            })
    return conflicts

def _appointment_conflict_409(conflicts: list) -> HTTPException:
    first = conflicts[0]
    who = first.get("patient_name") or "outro agendamento"
    reason = {"professional": "o profissional já tem atendimento",
              "room": "a sala já está ocupada",
              "both": "o profissional e a sala já estão ocupados"}[first["reason"]]
    return HTTPException(status_code=409, detail={
        "code": "appointment_conflict",
        "message": (f"Conflito de agenda: {reason} neste horário "
                    f"({who}, {first.get('start')} – {first.get('end')}). "
                    f"Escolha outro horário, sala ou profissional."),
        "conflicts": conflicts,
    })

@api_router.get("/patients")
async def list_patients(user: User = Depends(get_current_user)):
    # Agenda cadastra/atende; financeiro precisa da lista para faturar.
    require_any_permission(user, "agenda", "financial")
    patients = await db.patients.find(tenant_filter(user), {"_id": 0}).to_list(1000)
    return [_redact_patient(pat, user) for pat in patients]

@api_router.post("/patients")
async def create_patient(payload: PatientCreate, allow_duplicate: bool = False,
                         user: User = Depends(get_current_user)):
    require_permission(user, "agenda")
    data = payload.model_dump()
    confirmed = allow_duplicate or data.pop("allow_duplicate", False)
    try:
        data = normalize_patient_write(data)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    if not has_permission(user, "clinical"):
        for f in CLINICAL_PATIENT_FIELDS:
            data.pop(f, None)
    # Anti-duplicidade: mesmo CPF ou e-mail na clínica -> 409, salvo
    # confirmação explícita (allow_duplicate), que devolve duplicate_warning.
    duplicates = await _find_duplicate_patients(user, data)
    if duplicates and not confirmed:
        raise _duplicate_patient_409(duplicates)
    patient = Patient(owner_user_id=tenant_id(user), clinic_id=tenant_id(user),
                      **{k: v for k, v in data.items() if k in Patient.model_fields})
    d = patient.model_dump()
    # Derivados/outro lugar (patient_ficha): não gravar a duplicata.
    for field in ("age", "has_responsible", "notes"):
        d.pop(field, None)
    d["created_at"] = d["created_at"].isoformat()
    await db.patients.insert_one(d)
    d.pop("_id", None)
    await log_audit_access(
        user,
        "CRIOU_PACIENTE",
        d.get("name", ""),
        custom_description=f"Cadastrou um(a) novo(a) paciente no sistema: {d.get('name', 'Paciente')}."
    )
    result = _redact_patient(d, user)
    if duplicates:
        result["duplicate_warning"] = {
            "code": "duplicate_patient",
            "message": "Paciente cadastrado mesmo havendo CPF/e-mail igual na clínica.",
            "matches": duplicates,
        }
    return result

@api_router.get("/patients/{patient_id}")
async def get_patient(patient_id: str, user: User = Depends(get_current_user)):
    require_any_permission(user, "agenda", "financial")
    patient = await verify_patient_ownership(patient_id, user)
    await log_audit_access(
        user,
        "VISUALIZOU_FICHA_PACIENTE",
        patient.get("name", patient_id),
        custom_description=f"Abriu e visualizou a ficha clínica do(a) paciente {patient.get('name', 'Paciente')}."
    )
    return _redact_patient(patient, user)

@api_router.patch("/patients/{patient_id}")
async def update_patient(patient_id: str, payload: dict, user: User = Depends(get_current_user)):
    """Edição cadastral completa do paciente (allowlist de campos).

    Campos clínicos (queixa/diagnóstico/notas) só com a flag `clinical`;
    sem ela são ignorados (não apagam o que o titular registrou).
    Trocar CPF/e-mail para um já usado na clínica -> 409 duplicate_patient,
    salvo allow_duplicate=true no payload.
    """
    require_permission(user, "agenda")
    existing = await verify_patient_ownership(patient_id, user)
    confirmed = bool(payload.pop("allow_duplicate", False))
    allowed = {"photo_url", "name", "birth_date", "rg_cpf", "biological_sex",
               "gender_identity", "email", "phone", "address", "has_responsible",
               "responsible", "profession_vocal_demand", "interests", "status",
               # aliases legados: normalize_patient_write dobra nos canônicos
               "diagnosis", "gender", "cpf", "age",
               *CLINICAL_PATIENT_FIELDS}
    updates = {k: v for k, v in payload.items() if k in allowed}
    try:
        updates = normalize_patient_write(updates)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    if not has_permission(user, "clinical"):
        for f in CLINICAL_PATIENT_FIELDS:
            updates.pop(f, None)
    if "name" in updates and not str(updates["name"] or "").strip():
        raise HTTPException(status_code=400, detail="Nome do paciente não pode ficar vazio.")
    if "status" in updates and updates["status"] not in ("active", "inactive", "discharged"):
        raise HTTPException(status_code=400, detail="Status inválido: use active, inactive ou discharged.")
    if any(k in updates for k in ("rg_cpf", "email", "responsible")):
        merged = {**existing, **updates}
        duplicates = await _find_duplicate_patients(user, merged, exclude_patient_id=patient_id)
        if duplicates and not confirmed:
            raise _duplicate_patient_409(duplicates)
    else:
        duplicates = []
    if updates:
        await db.patients.update_one(
            tenant_filter(user, {"patient_id": patient_id}), {"$set": updates})
    updated = await db.patients.find_one(tenant_filter(user, {"patient_id": patient_id}), {"_id": 0})
    await log_audit_access(
        user,
        "EDITOU_PACIENTE",
        (updated or {}).get("name", patient_id),
        custom_description=f"Atualizou os dados cadastrais do(a) paciente {(updated or {}).get('name', 'Paciente')}."
    )
    result = _redact_patient(updated or {}, user)
    if duplicates:
        result["duplicate_warning"] = {
            "code": "duplicate_patient",
            "message": "Dados salvos mesmo havendo CPF/e-mail igual na clínica.",
            "matches": duplicates,
        }
    return result

@api_router.delete("/patients/{patient_id}")
async def delete_patient(patient_id: str, user: User = Depends(get_current_user)):
    require_doctor(user)
    await verify_patient_ownership(patient_id, user)
    await db.patients.delete_one(tenant_filter(user, {"patient_id": patient_id}))
    return {"ok": True}

@api_router.post("/patients/{patient_id}/invite")
async def invite_patient(patient_id: str, user: User = Depends(get_current_user)):
    require_permission(user, "agenda")
    pat = await verify_patient_ownership(patient_id, user)
    token = f"inv_{uuid.uuid4().hex[:16]}"
    await db.patient_invites.insert_one({
        "token": token, "patient_id": patient_id, "email": pat.get("email"),
        "clinic_id": tenant_id(user), "owner_user_id": tenant_id(user), "used": False,
        "expires_at": (datetime.now(timezone.utc) + timedelta(days=7)).isoformat(),
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    return {"token": token, "invite_link": f"/portal/join?token={token}"}

@api_router.post("/patients/link")
async def link_patient(payload: dict, user: User = Depends(get_current_user)):
    token = payload.get("token")
    if not token:
        raise HTTPException(status_code=400, detail="token required")
    inv = await db.patient_invites.find_one({"token": token, "used": False}, {"_id": 0})
    if not inv or (inv.get("expires_at") and inv["expires_at"] < datetime.now(timezone.utc).isoformat()):
        raise HTTPException(status_code=404, detail="Invalid or used invite")
    if inv.get("email") and user.email and inv["email"].strip().lower() != user.email.strip().lower():
        raise HTTPException(status_code=403, detail="Convite emitido para outro e-mail.")
    _inv_tenant = inv.get("clinic_id") or inv.get("owner_user_id")
    await db.patients.update_one(
        {"patient_id": inv["patient_id"],
         "$or": [{"clinic_id": _inv_tenant}, {"owner_user_id": _inv_tenant}]},
        {"$set": {"linked_user_id": user.user_id}})
    await db.users.update_one({"user_id": user.user_id}, {"$set": {
        "role": "patient", "patient_id": inv["patient_id"],
        "clinic_id": inv.get("clinic_id") or inv.get("owner_user_id"),
        "owner_user_id": inv.get("owner_user_id")}} )
    await db.patient_invites.update_one({"token": token}, {"$set": {"used": True}})
    return {"ok": True, "patient_id": inv["patient_id"]}

@api_router.post("/activities")
async def create_activity(activity: ActivityCreate, user: User = Depends(get_current_user)):
    require_permission(user, "clinical")
    await verify_patient_ownership(activity.patient_id, user)
    new_activity = activity.model_dump()
    new_activity["activity_id"] = f"act_{uuid4().hex[:8]}"
    new_activity["start_date"] = date.today().isoformat()
    new_activity["status"] = "completed" if new_activity["type"] == "clinica" else "in_progress"
    new_activity["days_total"] = 7
    new_activity["days_completed"] = [False, False, False, False, False, False, False]
    stamp_tenant(new_activity, user)
    await db.activities.insert_one(new_activity)
    del new_activity["_id"]
    return new_activity

@api_router.get("/activities")
async def get_activities(patient_id: Optional[str] = None, user: User = Depends(get_current_user)):
    require_permission(user, "clinical")
    if patient_id:
        await verify_patient_ownership(patient_id, user)
    q = tenant_filter(user, {"patient_id": patient_id} if patient_id else None)
    activities = await db.activities.find(q).to_list(100)
    for a in activities:
        a["_id"] = str(a["_id"])
    return activities

@api_router.patch("/activities/{activity_id}")
async def update_activity(activity_id: str, payload: dict, user: User = Depends(get_current_user)):
    """Edita atividade domiciliar/clínica (allowlist). 404 se inexistente."""
    require_permission(user, "clinical")
    existing = await db.activities.find_one(
        tenant_filter(user, {"activity_id": activity_id}))
    if not existing:
        raise HTTPException(status_code=404, detail="Atividade não encontrada.")
    allowed = {"title", "type", "description", "status", "days_completed",
               "days_total", "start_date"}
    updates = {k: v for k, v in payload.items() if k in allowed}
    if "status" in updates and updates["status"] not in ("in_progress", "completed", "paused", "cancelled"):
        raise HTTPException(status_code=400,
                            detail="Status inválido: use in_progress, completed, paused ou cancelled.")
    if "days_completed" in updates and not (
            isinstance(updates["days_completed"], list)
            and all(isinstance(d, bool) for d in updates["days_completed"])):
        raise HTTPException(status_code=400, detail="days_completed deve ser uma lista de booleanos.")
    if updates:
        await db.activities.update_one(
            tenant_filter(user, {"activity_id": activity_id}), {"$set": updates})
    updated = await db.activities.find_one(
        tenant_filter(user, {"activity_id": activity_id}))
    updated["_id"] = str(updated["_id"])
    return updated

@api_router.delete("/activities/{activity_id}")
async def delete_activity(activity_id: str, user: User = Depends(get_current_user)):
    require_permission(user, "clinical")
    result = await db.activities.delete_one(
        tenant_filter(user, {"activity_id": activity_id}))
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Atividade não encontrada.")
    return {"ok": True}

@api_router.post("/folders")
async def create_folder(folder: FolderCreate, user: User = Depends(get_current_user)):
    require_permission(user, "clinical")
    await verify_patient_ownership(folder.patient_id, user)
    new_folder = {
        "folder_id": f"fold_{uuid4().hex[:8]}",
        "patient_id": folder.patient_id,
        "name": folder.name,
        "date": date.today().isoformat()
    }
    stamp_tenant(new_folder, user)
    await db.folders.insert_one(new_folder)
    del new_folder["_id"]
    return new_folder

@api_router.get("/folders")
async def get_folders(patient_id: str, user: User = Depends(get_current_user)):
    require_permission(user, "clinical")
    await verify_patient_ownership(patient_id, user)
    folders = await db.folders.find(tenant_filter(user, {"patient_id": patient_id})).to_list(100)
    for f in folders:
        f["_id"] = str(f["_id"])
    return folders

ALLOWED_UPLOAD_EXTS = {"pdf", "png", "jpg", "jpeg", "webp", "gif", "mp3", "wav", "ogg", "webm", "mp4", "m4a", "docx", "xlsx", "csv", "txt"}
MAX_UPLOAD_BYTES = 25 * 1024 * 1024

@api_router.post("/attachments")
async def upload_attachment(
    patient_id: str = Form(...),
    folder_id: Optional[str] = Form(None),
    file: UploadFile = File(...),
    user: User = Depends(get_current_user)
):
    require_permission(user, "clinical")
    await verify_patient_ownership(patient_id, user)
    ext = (file.filename or "").rsplit(".", 1)[-1].lower() if "." in (file.filename or "") else ""
    if ext not in ALLOWED_UPLOAD_EXTS:
        raise HTTPException(status_code=400, detail="Tipo de arquivo não permitido.")
    data = await file.read()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Arquivo maior que 25 MB.")
    unique_filename = f"{uuid4().hex}.{ext}"
    rel_dir = os.path.join("uploads", tenant_id(user), patient_id)
    os.makedirs(rel_dir, exist_ok=True)
    file_path = os.path.join(rel_dir, unique_filename)
    with open(file_path, "wb") as buffer:
        buffer.write(data)
    attachment_id = f"att_{uuid4().hex[:12]}"
    new_attachment = stamp_tenant({
        "attachment_id": attachment_id,
        "patient_id": patient_id,
        "folder_id": folder_id,
        "name": os.path.basename(file.filename or unique_filename),
        "type": file.content_type,
        "size": f"{len(data) / (1024 * 1024):.2f} MB",
        "date": date.today().isoformat(),
        "file_url": f"/api/attachments/{attachment_id}/download",
        "file_path": file_path,
    }, user)
    await db.attachments.insert_one(new_attachment)
    new_attachment.pop("_id", None)
    await log_audit_access(user, "UPLOAD_ANEXO", patient_id)
    return new_attachment

@api_router.get("/attachments")
async def get_attachments(patient_id: str, user: User = Depends(get_current_user)):
    require_permission(user, "clinical")
    await verify_patient_ownership(patient_id, user)
    attachments = await db.attachments.find(
        tenant_filter(user, {"patient_id": patient_id})).to_list(100)
    for a in attachments:
        a["_id"] = str(a["_id"])
        a.pop("file_path", None)
    return attachments

async def _scoped_attachment(attachment_id: str, user: User) -> dict:
    attachment = await db.attachments.find_one(
        tenant_filter(user, {"attachment_id": attachment_id}))
    if not attachment:
        raise HTTPException(status_code=404, detail="Arquivo não encontrado")
    if user.role == "patient":
        await verify_patient_ownership(attachment["patient_id"], user)
    return attachment

@api_router.delete("/attachments/{attachment_id}")
async def delete_attachment(attachment_id: str, user: User = Depends(get_current_user)):
    require_permission(user, "clinical")
    attachment = await _scoped_attachment(attachment_id, user)
    path = os.path.realpath(attachment.get("file_path", ""))
    if path.startswith(os.path.realpath("uploads")) and os.path.exists(path):
        os.remove(path)
    await db.attachments.delete_one(tenant_filter(user, {"attachment_id": attachment_id}))
    return {"msg": "Arquivo deletado com sucesso"}

@api_router.get("/attachments/{attachment_id}/download")
async def download_attachment(attachment_id: str, user: User = Depends(get_current_user)):
    require_permission(user, "clinical")
    attachment = await _scoped_attachment(attachment_id, user)
    path = os.path.realpath(attachment.get("file_path", ""))
    allowed_roots = (os.path.realpath("uploads"), os.path.realpath("storage_data"))
    if not path.startswith(allowed_roots) or not os.path.exists(path):
        raise HTTPException(status_code=404, detail="Arquivo não encontrado no servidor.")
    await log_audit_access(user, "DOWNLOAD_ARQUIVO_SIGILOSO", attachment.get("patient_id"))
    return FileResponse(path, filename=attachment.get("name"))

@api_router.get("/attachments/download")
async def secure_download_file(file_url: str, patient_id: str = None, user: User = Depends(get_current_user)):
    require_permission(user, "clinical")
    # Compat: resolve pelo registro do anexo, nunca pelo caminho cru.
    attachment = await db.attachments.find_one(
        tenant_filter(user, {"$or": [{"file_url": file_url}, {"file_path": file_url.lstrip("/") }]}))
    if not attachment:
        raise HTTPException(status_code=404, detail="Arquivo não encontrado.")
    return await download_attachment(attachment["attachment_id"], user)

@api_router.post("/protocols")
async def save_protocol(protocol: ProtocolUpdate, user: User = Depends(get_current_user)):
    require_permission(user, "clinical")
    await verify_patient_ownership(protocol.patient_id, user)
    data = protocol.model_dump()
    if data["protocol_key"] == "qvv":
        try:
            data["domains"] = qvv_scores(data.get("answers", {}))
            data["score"] = data["domains"]["total"]
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
    stamp_tenant(data, user)
    await db.protocols.update_one(
        tenant_filter(user, {"patient_id": data["patient_id"], "protocol_key": data["protocol_key"]}),
        {"$set": data}, upsert=True
    )
    return {"msg": "Protocolo salvo com sucesso", "domains_calculados": data.get("domains")}

@api_router.get("/protocols")
async def get_protocols(patient_id: str, user: User = Depends(get_current_user)):
    require_permission(user, "clinical")
    await verify_patient_ownership(patient_id, user)
    protocols = await db.protocols.find(tenant_filter(user, {"patient_id": patient_id})).to_list(100)
    result = {"qvv": None, "capeV": None, "idv10": None, "esv": None}
    for p in protocols:
        key = p["protocol_key"]
        if key in result:
            result[key] = {
                "answers": p.get("answers", {}), "summary": p.get("summary", ""),
                "tip": p.get("tip", ""), "score": p.get("score", 0),
                "domains": p.get("domains"), "date": p.get("date", "")
            }
    return result


PROTOCOL_QUESTIONS = {
    "qvv": [f"QVV item {i}" for i in range(1, 11)],
    "idv10": [f"IDV-10 item {i}" for i in range(1, 11)],
    "esv": [f"ESV item {i}" for i in range(1, 31)],
}

@api_router.post("/patients/{patient_id}/protocols/{protocol_key}/invite")
async def invite_protocol(patient_id: str, protocol_key: str, user: User = Depends(get_current_user)):
    require_permission(user, "clinical")
    await verify_patient_ownership(patient_id, user)
    if protocol_key not in PROTOCOL_QUESTIONS:
        raise HTTPException(status_code=400, detail="Protocolo sem formulário público.")
    import secrets as _secrets
    token = _secrets.token_urlsafe(32)
    await db.protocol_invites.insert_one({
        "token_hash": hash_token(token), "patient_id": patient_id,
        "protocol_key": protocol_key, "clinic_id": tenant_id(user),
        "owner_user_id": tenant_id(user), "used": False,
        "expires_at": (datetime.now(timezone.utc) + timedelta(days=7)).isoformat(),
        "created_at": datetime.now(timezone.utc).isoformat()})
    return {"invite_link": f"/forms/protocolo/{token}", "expires_in_days": 7}

async def _protocol_invite(token: str) -> dict:
    inv = await db.protocol_invites.find_one({"token_hash": hash_token(token), "used": False})
    if not inv or inv.get("expires_at", "") < datetime.now(timezone.utc).isoformat():
        raise HTTPException(status_code=404, detail="Link inválido ou expirado.")
    return inv

@api_router.get("/public/protocols/{token}")
async def public_protocol_form(token: str):
    inv = await _protocol_invite(token)
    return {"protocol_key": inv["protocol_key"],
            "questions": PROTOCOL_QUESTIONS[inv["protocol_key"]]}

@api_router.post("/public/protocols/{token}")
async def submit_public_protocol(token: str, payload: dict):
    inv = await _protocol_invite(token)
    answers = payload.get("answers") or {}
    data = {"patient_id": inv["patient_id"], "protocol_key": inv["protocol_key"],
            "answers": answers, "summary": "", "tip": "", "score": 0,
            "date": date.today().isoformat(),
            "clinic_id": inv["clinic_id"], "owner_user_id": inv["owner_user_id"],
            "source": "public_form"}
    if inv["protocol_key"] == "qvv":
        try:
            data["domains"] = qvv_scores(answers)
            data["score"] = data["domains"]["total"]
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
    await db.protocols.update_one(
        {"clinic_id": inv["clinic_id"], "patient_id": inv["patient_id"],
         "protocol_key": inv["protocol_key"]}, {"$set": data}, upsert=True)
    await db.protocol_invites.update_one({"_id": inv["_id"]}, {"$set": {"used": True}})
    return {"ok": True}

@api_router.delete("/protocols/{patient_id}/{protocol_key}")
async def delete_protocol(patient_id: str, protocol_key: str, user: User = Depends(get_current_user)):
    require_permission(user, "clinical")
    await verify_patient_ownership(patient_id, user)
    await db.protocols.delete_one(tenant_filter(user, {"patient_id": patient_id, "protocol_key": protocol_key}))
    return {"msg": "Protocolo resetado"}

@api_router.get("/appointments")
async def list_appointments(user: User = Depends(get_current_user)):
    require_permission(user, "agenda")
    return await db.appointments.find(tenant_filter(user), {"_id": 0}).sort("start", 1).to_list(1000)

@api_router.post("/appointments")
async def create_appointment(payload: AppointmentCreate, user: User = Depends(get_current_user)):
    """Cria agendamento (e recorrências) com checagem de conflito.

    Sobreposição com o mesmo profissional ou a mesma sala física ->
    409 appointment_conflict (nada é gravado, nem as demais ocorrências
    da recorrência). Horário inválido -> 400.
    """
    require_permission(user, "agenda")
    owner_id = tenant_id(user)
    professional_id = payload.professional_id or owner_id
    patient_name = payload.title or "Evento"
    if payload.type == "paciente" and payload.patient_id:
        pat = await verify_patient_ownership(payload.patient_id, user)
        patient_name = pat["name"]

    occurrences = 1
    step_days = 0
    if payload.recurrence == "weekly":
        occurrences, step_days = 4, 7
    elif payload.recurrence == "biweekly":
        occurrences, step_days = 4, 14
    elif payload.recurrence == "monthly":
        occurrences, step_days = 4, 30

    start_dt = _parse_dt(payload.start, "start")
    end_dt = _parse_dt(payload.end, "end")
    if end_dt <= start_dt:
        raise HTTPException(status_code=400,
                            detail="Horário inválido: o fim deve ser depois do início.")

    # Valida TODAS as ocorrências antes de gravar qualquer uma.
    for i in range(occurrences):
        delta = timedelta(days=i * step_days)
        conflicts = await _check_appointment_conflicts(
            user, start=start_dt + delta, end=end_dt + delta,
            room=payload.room or "sala_1", mode=payload.mode,
            professional_id=professional_id)
        if conflicts:
            raise _appointment_conflict_409(conflicts)

    created_docs = []
    for i in range(occurrences):
        delta = timedelta(days=i * step_days)
        doc = {
            "appointment_id": f"apt_{uuid.uuid4().hex[:12]}",
            "clinic_id": tenant_id(user),
            "owner_user_id": owner_id,
            "professional_id": professional_id,
            "patient_id": payload.patient_id or "",
            "patient_name": patient_name,
            "title": payload.title or patient_name,
            "start": (start_dt + delta).isoformat(),
            "end": (end_dt + delta).isoformat(),
            "mode": payload.mode,
            "type": payload.type or "paciente",
            "room": payload.room or "sala_1",
            "recurrence": payload.recurrence or "none",
            "status": "scheduled",
            "notes": payload.notes,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        await db.appointments.insert_one(doc)
        doc.pop("_id", None)
        created_docs.append(doc)

    return created_docs[0]

@api_router.put("/templates/{template_id}/toggle")
async def toggle_template(template_id: str, payload: dict, user: User = Depends(get_current_user)):
    require_permission(user, "clinical")
    await db.templates.update_one(
        tenant_filter(user, {"id": template_id}),
        {"$set": {"active": payload.get("active", True)}}
    )
    return {"status": "success"}

@api_router.delete("/templates/{template_id}")
async def delete_template(template_id: str, user: User = Depends(get_current_user)):
    require_permission(user, "clinical")
    await db.templates.delete_one(tenant_filter(user, {"id": template_id}))
    return {"status": "success"}

@api_router.delete("/voice/challenges/attempts/{attempt_id}")
async def delete_challenge_attempt(attempt_id: str, user: User = Depends(get_current_user)):
    require_permission(user, "clinical")
    doc = await db.voice_challenges.find_one(tenant_filter(user, {"attempt_id": attempt_id}), {"_id": 0})
    if not doc:
        raise HTTPException(status_code=404)
    try:
        get_storage().delete(doc["storage_key"])
    except Exception:
        pass
    await db.voice_challenges.delete_one(tenant_filter(user, {"attempt_id": attempt_id}))
    return {"ok": True}

@api_router.get("/voice/challenges/audio/{attempt_id}/download")
async def download_challenge_audio(
    attempt_id: str,
    format: str = "wav",
    background_tasks: BackgroundTasks = BackgroundTasks(),
    user: User = Depends(get_current_user)
):
    require_permission(user, "clinical")
    doc = await db.voice_challenges.find_one(tenant_filter(user, {"attempt_id": attempt_id}), {"_id": 0})
    if not doc:
        raise HTTPException(status_code=404, detail="Análise não encontrada")

    storage = get_storage()
    local_path = storage.local_path(doc["storage_key"])
    if not os.path.exists(local_path):
        raise HTTPException(status_code=404, detail="Arquivo original não encontrado no disco")

    if format not in ["wav", "mp3", "ogg"]:
        format = "wav"

    safe_title = re.sub(r'[^A-Za-z0-9_]', '', str(doc.get("challenge_title") or "Desafio").replace(" ", "_"))
    safe_name = re.sub(r'[^A-Za-z0-9_]', '', str(doc.get("patient_name") or "Paciente").replace(" ", "_"))
    filename = f"{safe_title}_{safe_name}.{format}"

    try:
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=f".{format}")
        tmp_path = tmp.name
        tmp.close()
        cmd = ["ffmpeg", "-y", "-i", local_path, tmp_path]
        res = subprocess.run(cmd, capture_output=True)
        if res.returncode == 0:
            background_tasks.add_task(os.remove, tmp_path)
            return FileResponse(path=tmp_path, filename=filename, media_type=f"audio/{format}")
    except Exception:
        pass

    return FileResponse(path=local_path, filename=filename, media_type=doc.get("content_type", "audio/webm"))


# ==========================================
# ATUALIZAÇÃO SERVER.PY: LAUDO IA NO VOICELAB
# ==========================================
@api_router.post("/voice/analyses/{analysis_id}/report")
async def voice_report(analysis_id: str, user: User = Depends(get_current_user)):
    require_permission(user, "clinical")
    doc = await db.voice_analyses.find_one(tenant_filter(user, {"analysis_id": analysis_id}), {"_id": 0})
    if not doc:
        raise HTTPException(status_code=404, detail="Análise não encontrada")
    pat = await verify_patient_ownership(doc["patient_id"], user)

    prompt = build_clinical_prompt(patient_view(pat), doc.get("metrics") or {}, doc.get("notes") or "")
    if not external_ai_enabled():
        prompt = ""  # fail-closed LGPD: sem DPA/opt-in, nada sai p/ IA externa

    async def event_gen():
        full_report = ""
        result = await ai_complete(COPILOT_SYSTEM, prompt) if prompt else None
        if result:
            full_report = result[0]
            yield f"data: {json.dumps({'delta': full_report})}\n\n"
        else:
            fallback = (
                f"### Registro Acústico Descritivo (sem IA externa)\n\n"
                f"**Paciente:** {pat.get('name')} | **Tarefa:** {doc.get('task')}\n\n"
                f"* **Frequência Fundamental (F0):** {doc.get('metrics', {}).get('f0_mean_hz', 0)} Hz\n"
                f"* **Jitter (Local):** {doc.get('metrics', {}).get('jitter_local_pct', 0)}% (Referência: < 1.04%)\n"
                f"* **Shimmer (Local):** {doc.get('metrics', {}).get('shimmer_local_pct', 0)}% (Referência: < 3.81%)\n"
                f"* **HNR:** {doc.get('metrics', {}).get('hnr_db', 0)} dB (Referência: > 20 dB)\n\n"
                f"**Registro descritivo:** medidas instrumentais acima, sem interpretação diagnóstica ou conduta. Avaliação, diagnóstico e conduta são do profissional responsável."
            )
            full_report = fallback
            yield f"data: {json.dumps({'delta': fallback})}\n\n"

        await db.voice_analyses.update_one(
            tenant_filter(user, {"analysis_id": analysis_id}),
            {"$set": {"report": full_report, "report_generated_at": datetime.now(timezone.utc).isoformat()}}
        )
        yield f"data: {json.dumps({'done': True, 'report': full_report})}\n\n"

    return StreamingResponse(event_gen(), media_type="text/event-stream")

@api_router.patch("/appointments/{appointment_id}")
async def update_appointment(appointment_id: str, payload: dict, user: User = Depends(get_current_user)):
    """Edita/remarca agendamento (allowlist) com checagem de conflito.

    Remarcar para horário ocupado pelo mesmo profissional/sala ->
    409 appointment_conflict. Cancelar/falta (status cancelled/no_show)
    libera o horário. Inexistente/outra clínica -> 404.
    """
    require_permission(user, "agenda")
    existing = await db.appointments.find_one(
        tenant_filter(user, {"appointment_id": appointment_id}), {"_id": 0})
    if not existing:
        raise HTTPException(status_code=404, detail="Agendamento não encontrado.")
    allowed = {"title", "start", "end", "mode", "type", "room", "recurrence",
               "notes", "status", "professional_id", "patient_id"}
    updates = {k: v for k, v in payload.items() if k in allowed}
    if "status" in updates and updates["status"] not in ("scheduled", "done", "cancelled", "no_show"):
        raise HTTPException(status_code=400,
                            detail="Status inválido: use scheduled, done, cancelled ou no_show.")
    if "mode" in updates and updates["mode"] not in ("clinic", "telehealth"):
        raise HTTPException(status_code=400, detail="Modo inválido: use clinic ou telehealth.")
    if updates.get("patient_id") and updates["patient_id"] != existing.get("patient_id"):
        pat = await verify_patient_ownership(updates["patient_id"], user)
        updates["patient_name"] = pat["name"]
    merged = {**existing, **updates}
    start_dt = _parse_dt(merged.get("start"), "start")
    end_dt = _parse_dt(merged.get("end"), "end")
    if end_dt <= start_dt:
        raise HTTPException(status_code=400,
                            detail="Horário inválido: o fim deve ser depois do início.")
    if str(merged.get("status") or "scheduled").lower() not in _NON_BLOCKING_STATUSES:
        conflicts = await _check_appointment_conflicts(
            user, start=start_dt, end=end_dt,
            room=merged.get("room"), mode=merged.get("mode"),
            professional_id=merged.get("professional_id") or tenant_id(user),
            exclude_appointment_id=appointment_id)
        if conflicts:
            raise _appointment_conflict_409(conflicts)
    if updates:
        await db.appointments.update_one(
            tenant_filter(user, {"appointment_id": appointment_id}), {"$set": updates})
    return await db.appointments.find_one(
        tenant_filter(user, {"appointment_id": appointment_id}), {"_id": 0})

@api_router.delete("/appointments/{appointment_id}")
async def delete_appointment(appointment_id: str, user: User = Depends(get_current_user)):
    require_permission(user, "agenda")
    result = await db.appointments.delete_one(
        tenant_filter(user, {"appointment_id": appointment_id}))
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Agendamento não encontrado.")
    return {"ok": True}

@api_router.get("/records")
async def get_records(patient_id: str, user: User = Depends(get_current_user)):
    # Prontuário SOAP: secretária só com a flag clinical concedida.
    require_permission(user, "clinical")
    await verify_patient_ownership(patient_id, user)
    registros = await db.records.find(tenant_filter(user, {"patient_id": patient_id})).to_list(length=100)
    for r in registros:
        r["_id"] = str(r["_id"])
    return registros

@api_router.post("/records")
async def create_record(record: SoapCreate, user: User = Depends(get_current_user)):
    # Evolução clínica é ato do profissional titular (não da equipe).
    require_doctor(user)
    await verify_patient_ownership(record.patient_id, user)
    data = record.model_dump()
    data["record_id"] = f"rec_{uuid.uuid4().hex[:12]}"
    data["clinic_id"] = tenant_id(user)
    data["owner_user_id"] = tenant_id(user)
    data["author_user_id"] = user.user_id
    data["created_at"] = datetime.now(timezone.utc).isoformat()
    await db.records.insert_one(data)
    await log_audit_access(user, "NOVA_EVOLUCAO_CLINICA", record.patient_id)
    return {"msg": "Evolução salva com sucesso!"}

@api_router.get("/reports/evolution/compile")
async def compile_soap_history(patient_id: str, user: User = Depends(get_current_user)):
    require_permission(user, "clinical")
    pat = await verify_patient_ownership(patient_id, user)
    records = await db.records.find(tenant_filter(user, {"patient_id": patient_id})).sort("session_date", 1).to_list(500)

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4)
    styles = getSampleStyleSheet()
    story = [
        Paragraph("<b>COMPILADO DE EVOLUÇÃO CLÍNICA (SOAP)</b>", styles['Heading1']),
        Paragraph(f"<b>Paciente:</b> {pat.get('name')} | <b>Gerado em:</b> {datetime.now().strftime('%d/%m/%Y')}", styles['Normal']),
        Spacer(1, 20)
    ]
    for r in records:
        presenca = "Falta" if r.get('attendance') == 'falta' else "Presente"
        story.append(Paragraph(f"<b>Data: {r.get('session_date')} ({presenca})</b>", styles['Heading4']))
        if r.get('attendance') == 'falta':
            story.append(Paragraph(f"<b>Motivo:</b> {r.get('absence_reason', 'Não informado')}", styles['Normal']))
        else:
            if r.get('subjective'): story.append(Paragraph(f"<b>S:</b> {r.get('subjective')}", styles['Normal']))
            if r.get('objective'): story.append(Paragraph(f"<b>O:</b> {r.get('objective')}", styles['Normal']))
            if r.get('assessment'): story.append(Paragraph(f"<b>A:</b> {r.get('assessment')}", styles['Normal']))
            if r.get('plan'): story.append(Paragraph(f"<b>P:</b> {r.get('plan')}", styles['Normal']))
        story.append(Spacer(1, 10))
    doc.build(story)
    buffer.seek(0)
    return Response(
        content=buffer.getvalue(), media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=Prontuario_{pat.get('name', 'Paciente').replace(' ', '_')}.pdf"}
    )


# ==========================================
# COMPLEMENTO OFICIAL: BI DASHBOARD + PORTAL DO PACIENTE
# ==========================================
@api_router.get("/dashboard/stats")
async def dashboard_stats(user: User = Depends(get_current_user)):
    require_roles(user, "doctor", "secretary")
    all_patients = await db.patients.find(tenant_filter(user), {"_id": 0}).to_list(1000)
    active_patients = [p for p in all_patients if p.get("status", "active") == "active"]
    
    now = datetime.now(timezone.utc)
    today = now.date().isoformat()
    tomorrow = (now + timedelta(days=1)).date().isoformat()
    week_end = (now + timedelta(days=7)).date().isoformat()

    apts_today = await db.appointments.find(tenant_filter(user, {"start": {"$gte": today, "$lt": tomorrow}}), {"_id": 0}).to_list(200)
    apts_week = await db.appointments.count_documents(tenant_filter(user, {"start": {"$gte": today, "$lt": week_end}}))
    records_count = await db.records.count_documents(tenant_filter(user))

    total_p = len(all_patients) or 1
    pediatric_count = sum(1 for p in all_patients if (derived_age(p) or 99) <= 12)
    bi_pediatric_pct = round((pediatric_count / total_p) * 100) if all_patients else 0
    bi_active_pct = round((len(active_patients) / total_p) * 100) if all_patients else 0

    all_apts = await db.appointments.find(tenant_filter(user), {"_id": 0}).to_list(2000)
    def _pct(part, whole):
        return round(100 * part / whole) if whole else 0
    presential = sum(1 for a in all_apts if a.get("mode") != "telehealth")
    done = sum(1 for a in all_apts if a.get("status") == "done")
    no_show = sum(1 for a in all_apts if a.get("status") == "no_show")
    linked = sum(1 for p in all_patients if p.get("linked_user_id"))
    if not has_permission(user, "agenda"):
        apts_today, apts_week = [], 0
    if not has_permission(user, "clinical"):
        records_count = 0
    acts = await db.activities.find(tenant_filter(user)).to_list(2000)
    act_days = [d for a in acts for d in (a.get("days_completed") or [])]
    return {
        "bi_presential_pct": _pct(presential, len(all_apts)),
        "bi_online_pct": _pct(len(all_apts) - presential, len(all_apts)),
        "bi_presence_pct": _pct(done, done + no_show),
        "bi_absence_pct": _pct(no_show, done + no_show),
        "bi_app_adoption": f"{_pct(linked, len(all_patients))}%" if all_patients else "sem dados",
        "bi_app_exercises": f"{_pct(sum(1 for d in act_days if d), len(act_days))}%" if act_days else "sem dados",
        "total_patients": len(active_patients),
        "appointments_today": len(apts_today),
        "appointments_week": apts_week,
        "records_count": records_count,
        "today_list": apts_today,
        "bi_pediatric_pct": bi_pediatric_pct,
        "bi_adult_pct": 100 - bi_pediatric_pct,
        "bi_active_pct": bi_active_pct,
        "bi_inactive_pct": 100 - bi_active_pct,
    }

@api_router.get("/portal/dashboard")
async def get_patient_portal_dashboard(user: User = Depends(get_current_user)):
    require_roles(user, "patient")
    patient_record = await db.patients.find_one(
        tenant_filter(user, {"linked_user_id": user.user_id}), {"_id": 0})
    if not patient_record:
        raise HTTPException(status_code=404, detail="Paciente não vinculado a esta conta.")
    pid = patient_record["patient_id"]
    user_record = await db.users.find_one({"user_id": user.user_id}, {"_id": 0})
    notif_settings = (user_record or {}).get("notif_settings") or {
        "whatsapp": True, "sessionReminders": True, "diaryAlerts": True, "vocalTips": False
    }
    hoje_str = datetime.now(timezone.utc).isoformat()[:10]
    sessoes = await db.appointments.find(
        tenant_filter(user, {"patient_id": pid, "start": {"$gte": hoje_str}}),
        {"_id": 0}).sort("start", 1).to_list(20)
    proxima_sessao = sessoes[0] if sessoes else None
    if proxima_sessao:
        proxima_sessao["start_time"] = proxima_sessao.get("start")
    diarios = await db.templates.find(
        tenant_filter(user, {"active": True})).to_list(50)
    for d in diarios:
        d["_id"] = str(d["_id"])
    atividades_bd = await db.activities.find(
        tenant_filter(user, {"patient_id": pid, "status": "in_progress"})).to_list(100)
    atividades_reais = []
    for act in atividades_bd:
        act["_id"] = str(act["_id"])
        act["id"] = act.get("activity_id") or str(act["_id"])
        atividades_reais.append(act)
    primeiro_nome = (patient_record.get("name") or user.name).split()[0]
    return {
        "status": "success",
        "patient": {"name": patient_record.get("name", user.name),
                    "first_name": primeiro_nome, "email": user.email,
                    "patient_id": pid},
        "nextSession": proxima_sessao,
        "diaries": diarios,
        "settings": notif_settings,
        "activities": atividades_reais
    }

@api_router.post("/portal/activities/complete")
async def complete_patient_activity(payload: dict, user: User = Depends(get_current_user)):
    require_roles(user, "patient")
    pat = await db.patients.find_one(tenant_filter(user, {"linked_user_id": user.user_id}), {"patient_id": 1})
    if not pat:
        raise HTTPException(status_code=404, detail="Paciente não vinculado.")
    act_id = payload.get("activity_id") or payload.get("id")
    await db.patient_records.insert_one({
        "clinic_id": tenant_id(user), "owner_user_id": tenant_id(user),
        "patient_id": pat["patient_id"],
        "patient_email": user.email.lower().strip(),
        "type": "activity_completed",
        "activity_id": act_id,
        "activity_title": payload.get("title"),
        "timestamp": datetime.now(timezone.utc).isoformat()
    })
    if act_id:
        act = await db.activities.find_one(tenant_filter(user,
            {"patient_id": pat["patient_id"], "$or": [{"activity_id": act_id}, {"id": act_id}]}))
        if act:
            days = act.get("days_completed", [False]*7)
            for i in range(len(days)):
                if not days[i]:
                    days[i] = True
                    break
            await db.activities.update_one({"_id": act["_id"]}, {"$set": {"days_completed": days}})
    return {"status": "success", "message": "Treino registrado na clínica!"}

@api_router.post("/portal/diaries/submit")
async def submit_patient_diary(payload: dict, user: User = Depends(get_current_user)):
    require_roles(user, "patient")
    pat = await db.patients.find_one(tenant_filter(user, {"linked_user_id": user.user_id}), {"patient_id": 1})
    if not pat:
        raise HTTPException(status_code=404, detail="Paciente não vinculado.")
    await db.patient_records.insert_one({
        "clinic_id": tenant_id(user), "owner_user_id": tenant_id(user),
        "patient_id": pat["patient_id"],
        "patient_email": user.email.lower().strip(),
        "type": "diary_submitted",
        "diary_id": payload.get("diary_id"),
        "diary_title": payload.get("title", "Diário Vocal"),
        "answers": payload.get("answers", {}),
        "timestamp": datetime.now(timezone.utc).isoformat()
    })
    return {"status": "success", "message": "Diário enviado com sucesso!"}

@api_router.post("/portal/settings")
async def save_portal_settings(payload: dict, user: User = Depends(get_current_user)):
    require_roles(user, "patient")
    await db.users.update_one({"user_id": user.user_id}, {"$set": {"notif_settings": payload}})
    return {"status": "success"}


# ==========================================
# 5. COPILOTO IA E ANALYTICS CLÍNICO
# ==========================================
class CopilotRequest(BaseModel):
    session_id: str
    message: str
    patient_id: Optional[str] = None

class AnalyticsRequest(BaseModel):
    patient_id: str

# COPILOT_SYSTEM: ver copilot_guardrails.py (escopo documental/educacional)

@api_router.post("/copilot/chat")
async def copilot_chat(payload: CopilotRequest, user: User = Depends(get_current_user)):
    require_permission(user, "clinical")
    verdict = check_request(payload.message)
    if not verdict["allowed"] or not external_ai_enabled():
        text = (EMERGENCY_NOTICE + "\n\n" if verdict["emergency"] else "") + (
            REFUSAL if not verdict["allowed"] else
            "Copiloto externo desativado (fail-closed LGPD): nenhum dado é enviado a Gemini/OpenRouter até o operador validar DPA/subprocessadores, transferência internacional e base legal e definir COPILOT_EXTERNAL_AI_ENABLED=true. Nenhuma chamada externa foi feita.")
        async def refusal_gen():
            yield f"data: {json.dumps({'delta': text})}\n\n"
            yield f"data: {json.dumps({'done': True})}\n\n"
        return StreamingResponse(refusal_gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
    await db.copilot_messages.insert_one({
        "clinic_id": tenant_id(user),
        "session_id": payload.session_id, "user_id": user.user_id,
        "role": "user", "content": payload.message,
        "created_at": datetime.now(timezone.utc).isoformat(),
    })

    history = await db.copilot_messages.find(
        {"session_id": payload.session_id, "user_id": user.user_id}, {"_id": 0}
    ).sort("created_at", 1).to_list(50)
    ctx = "\n".join([f"{m['role'].upper()}: {m['content']}" for m in history[:-1]])

    contexto_paciente = ""
    if payload.patient_id:
        try:
            pat = await verify_patient_ownership(payload.patient_id, user)
            if pat:
                challenges = await db.voice_challenges.find(tenant_filter(user, {"patient_id": payload.patient_id})).to_list(3)
                protocols = await db.protocols.find(tenant_filter(user, {"patient_id": payload.patient_id})).to_list(3)
                contexto_paciente = f"\n\n--- DADOS DO PRONTUÁRIO SELECIONADO (anonimizado) ---\nPaciente: [PACIENTE] | Faixa etária: {age_band(derived_age(pat))}\n"
                if challenges:
                    contexto_paciente += "\nTESTES ACÚSTICOS RECENTES:\n"
                    for c in challenges:
                        m = c.get('metrics', {})
                        if m:
                            contexto_paciente += f"- {c.get('challenge_title')}: F0={m.get('f0_mean_hz')}Hz, Jitter={m.get('jitter_local_pct')}%\n"
                if protocols:
                    contexto_paciente += "\nPROTOCOLOS APLICADOS:\n"
                    for p in protocols:
                        contexto_paciente += f"- {p.get('protocol_key').upper()}: Escore {p.get('score')}\n"
                contexto_paciente += "----------------------------------------\n\n"
        except Exception as e:
            print(f"⚠️ Aviso ao buscar dados do paciente: {e}")

    _pname = (pat.get("name") if payload.patient_id and 'pat' in locals() and pat else "") or ""
    prompt_final = anonymize_text(contexto_paciente + (f"Histórico do Chat:\n{ctx}\n\n" if ctx else "") + f"Entrada do Fonoaudiólogo: {payload.message}", _pname)

    async def event_gen():
        result = await ai_complete(COPILOT_SYSTEM, prompt_final)
        if not result:
            text = ("Nenhum provedor de IA aprovado disponível no momento (fail-closed): "
                    "nada foi enviado a provedor não aprovado. Posso ajudar localmente a "
                    "organizar registros e listar perguntas de verificação; tente novamente depois.")
            yield f"data: {json.dumps({'delta': text})}\n\n"
            yield f"data: {json.dumps({'done': True})}\n\n"
            return
        full_report, _provider, _model = result
        yield f"data: {json.dumps({'delta': full_report})}\n\n"

        try:
            await db.copilot_messages.insert_one({
                "clinic_id": tenant_id(user),
                "session_id": payload.session_id, "user_id": user.user_id,
                "role": "assistant", "content": full_report,
                "created_at": datetime.now(timezone.utc).isoformat(),
            })
        except:
            pass
        yield f"data: {json.dumps({'done': True})}\n\n"

    return StreamingResponse(event_gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

@api_router.get("/copilot/history/{session_id}")
async def copilot_history(session_id: str, user: User = Depends(get_current_user)):
    require_permission(user, "clinical")
    return await db.copilot_messages.find({"session_id": session_id, "user_id": user.user_id}, {"_id": 0}).sort("created_at", 1).to_list(200)

@api_router.post("/copilot/analytics")
async def clinical_analytics(payload: AnalyticsRequest, user: User = Depends(get_current_user)):
    require_permission(user, "clinical")
    if not external_ai_enabled():
        return {"analytics": "Resumo por IA externa desativado (fail-closed LGPD) até validação de DPA/base legal pelo operador. Nenhum dado foi enviado externamente."}
    await verify_patient_ownership(payload.patient_id, user)
    records = await db.records.find(tenant_filter(user, {"patient_id": payload.patient_id})).sort("session_date", -1).to_list(15)
    if len(records) < 2:
        return {"analytics": "Não há volume de registros suficiente para traçar um gráfico evolutivo. É necessário no mínimo 2 sessões."}

    hist_txt = anonymize_text("\n\n".join([
        f"Data: {r['session_date']} - Status: {r.get('attendance')}\nS: {r.get('subjective','')}\nO: {r.get('objective','')}\nA: {r.get('assessment','')}\nP: {r.get('plan','')}"
        for r in records
    ]))
    prompt = (
        "Faça apenas um resumo documental descritivo do que o profissional já registrou (datas, presença e temas registrados), sem avaliar progresso, sem diagnóstico, sem prognóstico e sem conduta, em até 2 parágrafos.\n\n"
        f"HISTÓRICO:\n{hist_txt}"
    )
    result = await ai_complete(COPILOT_SYSTEM, prompt)
    if result:
        return {"analytics": result[0]}
    return {"analytics": "Nenhum provedor de IA aprovado disponível (fail-closed); nenhum dado enviado a provedor não aprovado."}


# ==========================================
# 6. VOICE LAB (PRAAT) E DESAFIOS VOCAIS
# ==========================================
def analyze_audio(file_path: str, pitch_floor: float = 75.0, pitch_ceiling: float = 600.0):
    # Padrao Praat Voice Report (2026-12-18): floor 75 Hz (100 p/ feminino,
    # configuravel), ceiling 600 Hz, time step 0.0 = automatico
    # (0.75/floor = 0.01 s a 75 Hz; no parselmouth isso e time_step=None).
    # Jitter/shimmer: Get jitter/shimmer (local) do Praat sobre PointProcess
    # (cc) — so ciclos vozeados entram; filtros max period factor 1.3 e
    # max amplitude factor 1.6 descartam pares com salto de oitava/pausa.
    base_dir = os.path.dirname(os.path.abspath(__file__))
    if "storage_data" in file_path:
        sub_path = file_path[file_path.find("storage_data"):]
        clean_path = os.path.join(base_dir, sub_path)
    else:
        clean_path = os.path.normpath(file_path)

    metrics = {
        "duration_sec": 0.0, "phonation_time_sec": 0.0,
        "f0_mean_hz": 0.0, "f0_std_hz": 0.0,
        "jitter_local_pct": 0.0, "shimmer_local_pct": 0.0,
        "hnr_db": 0.0, "intensity_db": 0.0, "cpp_db": None,  # CPP não medido (sem Praat CPPS aqui)
        "f0_min_hz": 0.0, "f0_max_hz": 0.0, "f0_median_hz": 0.0,
        "pitch_timeline": {"time": [], "freq": []},
        "intensity_timeline": {"time": [], "db": []},
        "formants_timeline": {"time": [], "f1": [], "f2": [], "f3": []},
        "wave_timeline": [],
        # Envelope min/max por coluna (picos reais, sem aliasing de amostragem)
        "wave_envelope": {"min": [], "max": [], "peak": 0.0},
        # Espectrograma REAL do Praat (grade dB normalizada 0-255), banda estreita/larga
        "spectrogram": {"max_freq_hz": 5000, "db_range": 70, "bands": {}},
        "analysis_params": {"pitch_floor_hz": pitch_floor, "pitch_ceiling_hz": pitch_ceiling,
                            "time_step_sec": 0.0,  # 0.0 = automatico do Praat
                            "jitter": {"shortest_period_sec": 0.0001, "longest_period_sec": 0.02,
                                       "max_period_factor": 1.3},
                            "shimmer": {"shortest_period_sec": 0.0001, "longest_period_sec": 0.02,
                                        "max_period_factor": 1.3, "max_amplitude_factor": 1.6},
                            # escalas de exibicao (View & Edit do Praat)
                            "display": {"spectrogram_hz": [0, 5000], "pitch_hz": [50, 800],
                                        "intensity_db": [50, 100]},
                            "formant_max_hz": 5500, "spectrogram_max_freq_hz": 5000},
    }
    if not os.path.exists(clean_path):
        return metrics

    try:
        sound = parselmouth.Sound(clean_path)
        duration = sound.get_total_duration()
        metrics["duration_sec"] = round(duration, 2)

        pitch = sound.to_pitch(time_step=None, pitch_floor=pitch_floor, pitch_ceiling=pitch_ceiling)
        f0_mean = call(pitch, "Get mean", 0, 0, "Hertz")
        f0_std = call(pitch, "Get standard deviation", 0, 0, "Hertz")
        if not np.isnan(f0_mean): metrics["f0_mean_hz"] = round(f0_mean, 2)
        if not np.isnan(f0_std): metrics["f0_std_hz"] = round(f0_std, 2)

        intensity = sound.to_intensity()
        int_mean = call(intensity, "Get mean", 0, 0, "energy")
        if not np.isnan(int_mean): metrics["intensity_db"] = round(int_mean, 2)

        formants = call(sound, "To Formant (burg)", 0.0, 5, 5500, 0.025, 50)

        try:
            pulses = call([sound, pitch], "To PointProcess (cc)")
            jitter = call(pulses, "Get jitter (local)", 0, 0, 0.0001, 0.02, 1.3) * 100
            shimmer = call([sound, pulses], "Get shimmer (local)", 0, 0, 0.0001, 0.02, 1.3, 1.6) * 100
            if not np.isnan(jitter): metrics["jitter_local_pct"] = round(jitter, 3)
            if not np.isnan(shimmer): metrics["shimmer_local_pct"] = round(shimmer, 3)
        except:
            pass

        try:
            harmonicity = call(sound, "To Harmonicity (cc)", 0.01, pitch_floor, 0.1, 1.0)
            hnr = call(harmonicity, "Get mean", 0, 0)
            if not np.isnan(hnr): metrics["hnr_db"] = round(hnr, 2)
        except:
            pass

        # Tempo de fonação + F0 min/max/mediana (antes phonation_time ficava 0.0)
        try:
            pv = pitch.selected_array['frequency'].astype(float)
            voiced = pv[pv > 0]
            xs_pitch = pitch.xs()
            frame_step = float(xs_pitch[1] - xs_pitch[0]) if len(xs_pitch) > 1 else 0.01
            metrics["phonation_time_sec"] = round(float(voiced.size * frame_step), 2)
            if voiced.size:
                metrics["f0_min_hz"] = round(float(voiced.min()), 2)
                metrics["f0_max_hz"] = round(float(voiced.max()), 2)
                metrics["f0_median_hz"] = round(float(np.median(voiced)), 2)
        except Exception:
            pass

        # Espectrograma real (Praat): estreita=janela 30ms (harmônicos),
        # larga=janela 5ms (pulsos glóticos). Grade dB com faixa dinâmica de
        # 70 dB (padrão visual do Praat), max-pool p/ <=600 colunas x <=128 linhas.
        for band, window in (("estreita", 0.03), ("larga", 0.005)):
            try:
                spec = sound.to_spectrogram(window_length=window, maximum_frequency=5000,
                                            time_step=max(0.002, duration / 480.0),
                                            frequency_step=20)
                db = 10 * np.log10(np.asarray(spec.values, dtype=float) + 1e-12)
                rows, cols = db.shape
                r_pool = max(1, int(np.ceil(rows / 96)))
                c_pool = max(1, int(np.ceil(cols / 480)))
                pr, pc = rows // r_pool * r_pool, cols // c_pool * c_pool
                pooled = db[:pr, :pc].reshape(pr // r_pool, r_pool, pc // c_pool, c_pool).max(axis=(1, 3))
                db_max = float(pooled.max()) if pooled.size else 0.0
                norm = np.clip((pooled - (db_max - 70.0)) / 70.0, 0, 1)
                metrics["spectrogram"]["bands"][band] = {
                    "window_sec": window,
                    "rows": int(pooled.shape[0]), "cols": int(pooled.shape[1]),
                    "db_max": round(db_max, 2),
                    # linha 0 = frequência mais baixa (como no Praat);
                    # bytes 0-255 em base64 (payload enxuto)
                    "values_b64": base64.b64encode(
                        (norm * 255).astype(np.uint8).tobytes()).decode("ascii"),
                }
            except Exception as e_spec:
                print(f"[Aviso] Espectrograma {band} falhou: {e_spec}")

        try:
            raw_wave = sound.values[0].astype(float)
            max_amp = float(np.max(np.abs(raw_wave))) if raw_wave.size else 0.0
            metrics["wave_envelope"]["peak"] = round(max_amp, 4)
            if max_amp > 0:
                raw_wave = raw_wave / max_amp
            # Envelope min/max por coluna: preserva os picos reais.
            # (Antes: 1 amostra a cada N perdia picos — aliasing.)
            n_cols = min(1000, raw_wave.size)
            if n_cols:
                edges = np.linspace(0, raw_wave.size, n_cols + 1).astype(int)
                mins, maxs = [], []
                for i in range(n_cols):
                    seg = raw_wave[edges[i]:max(edges[i] + 1, edges[i + 1])]
                    mins.append(round(float(seg.min()), 4))
                    maxs.append(round(float(seg.max()), 4))
                metrics["wave_envelope"]["min"] = mins
                metrics["wave_envelope"]["max"] = maxs
                metrics["wave_timeline"] = maxs

            for t_val, f_val in zip(pitch.xs(), pitch.selected_array['frequency']):
                if f_val > 0:
                    metrics["pitch_timeline"]["time"].append(round(float(t_val), 3))
                    metrics["pitch_timeline"]["freq"].append(round(float(f_val), 2))

            for t_val, i_val in zip(intensity.xs(), intensity.values[0]):
                if i_val > 0:
                    metrics["intensity_timeline"]["time"].append(round(float(t_val), 3))
                    metrics["intensity_timeline"]["db"].append(round(float(i_val), 2))

            # Formantes em TODA a duração, como no Praat: nos trechos de
            # silêncio/ruído/não-vozeados o Burg devolve valores espalhados
            # (os "pontinhos" do Praat). Não filtrar por pitch>0 — a
            # padronização com o Praat evita confundir a fonoaudióloga.
            # (Pitch continua indefinido/ausente nesses trechos, igual ao Praat.)
            step = 0.01
            t = 0
            while t < duration:
                f1 = call(formants, "Get value at time", 1, t, "Hertz", "Linear")
                f2 = call(formants, "Get value at time", 2, t, "Hertz", "Linear")
                f3 = call(formants, "Get value at time", 3, t, "Hertz", "Linear")
                metrics["formants_timeline"]["time"].append(round(t, 3))
                metrics["formants_timeline"]["f1"].append(round(f1, 2) if not np.isnan(f1) else 0)
                metrics["formants_timeline"]["f2"].append(round(f2, 2) if not np.isnan(f2) else 0)
                metrics["formants_timeline"]["f3"].append(round(f3, 2) if not np.isnan(f3) else 0)
                t += step
        except Exception as e_mat:
            print(f"[Aviso] Falha ao extrair matriz gráfica: {e_mat}")
    except Exception as e:
        print(f"[ERRO GRAVE NA ANÁLISE]: {e}")

    return metrics

@api_router.post("/voice/upload")
async def voice_upload(
    file: UploadFile = File(...),
    patient_id: str = Form(...),
    task: str = Form("sustained_vowel"),
    notes: Optional[str] = Form(None),
    user: User = Depends(get_current_user),
):
    require_permission(user, "clinical")
    pat = await verify_patient_ownership(patient_id, user)
    data = await file.read()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Arquivo maior que 25 MB.")
    analysis_id = f"vox_{uuid.uuid4().hex[:14]}"
    ct = (file.content_type or "").lower()
    ext_map = {"audio/wav": ".wav", "audio/x-wav": ".wav", "audio/wave": ".wav", "audio/mpeg": ".mp3", "audio/mp3": ".mp3", "audio/webm": ".webm", "video/webm": ".webm", "audio/ogg": ".ogg", "audio/mp4": ".m4a", "audio/x-m4a": ".m4a"}
    ext = ext_map.get(ct, ".wav")
    storage_key = f"voice/{tenant_id(user)}/{patient_id}/{analysis_id}{ext}"

    storage = get_storage()
    storage.save_bytes(storage_key, data)

    base_dir = os.path.dirname(os.path.abspath(__file__))
    real_absolute_path = os.path.join(base_dir, "storage_data", storage_key)
    os.makedirs(os.path.dirname(real_absolute_path), exist_ok=True)
    with open(real_absolute_path, "wb") as f:
        f.write(data)

    metrics_result = analyze_audio(real_absolute_path) or {}

    raw_gender = pat.get("biological_sex") or pat.get("gender")
    p_gender = str(raw_gender).lower() if raw_gender else "unknown"
    p_age = derived_age(pat)  # birth_date; age legado só como fallback

    if p_age is not None and p_age < 12: f0_min, f0_max = 220, 300
    elif p_gender in ["m", "masculino", "male", "homem"]: f0_min, f0_max = 80, 150
    elif p_gender in ["f", "feminino", "female", "mulher"]: f0_min, f0_max = 150, 250
    else: f0_min, f0_max = 80, 250

    metrics_result.update({
        "normative_ranges": {
            "f0_mean_hz": {"min": f0_min, "max": f0_max},
            "jitter_local_pct": {"max": 1.04},
            "shimmer_local_pct": {"max": 3.81},
            "hnr_db": {"min": 20},
            "cpp_db": {"min": 12}
        },
        "patient_demographics_used": {"age": p_age, "gender": p_gender}
    })

    doc = {
        "clinic_id": tenant_id(user),
        "analysis_id": analysis_id, "owner_user_id": tenant_id(user),
        "patient_id": patient_id, "patient_name": pat.get("name", "Paciente"),
        "task": task, "notes": notes, "storage_key": storage_key,
        "storage_backend": storage.kind, "content_type": ct or "application/octet-stream",
        "metrics": metrics_result, "report": None,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.voice_analyses.insert_one(doc)
    doc.pop("_id", None)

    await log_audit_access(
        user,
        "NOVA_ANALISE_VOICE_LAB",
        pat.get("name", patient_id),
        custom_description=f"Realizou uma nova análise acústica (Praat) no Voice Lab para o(a) paciente {pat.get('name', 'Paciente')}."
    )
    return doc

@api_router.get("/voice/analyses")
async def list_voice_analyses(patient_id: Optional[str] = None, user: User = Depends(get_current_user)):
    require_permission(user, "clinical")
    if patient_id:
        await verify_patient_ownership(patient_id, user)
    q = tenant_filter(user, {"patient_id": patient_id} if patient_id else None)
    return await db.voice_analyses.find(q, {"_id": 0}).sort("created_at", -1).to_list(200)

@api_router.get("/voice/analyses/{analysis_id}")
async def get_voice_analysis(analysis_id: str, user: User = Depends(get_current_user)):
    require_permission(user, "clinical")
    doc = await db.voice_analyses.find_one(tenant_filter(user, {"analysis_id": analysis_id}), {"_id": 0})
    if not doc:
        raise HTTPException(status_code=404)
    return doc

@api_router.delete("/voice/analyses/{analysis_id}")
async def delete_voice_analysis(analysis_id: str, user: User = Depends(get_current_user)):
    require_permission(user, "clinical")
    doc = await db.voice_analyses.find_one(tenant_filter(user, {"analysis_id": analysis_id}), {"_id": 0})
    if not doc:
        raise HTTPException(status_code=404)
    try:
        get_storage().delete(doc["storage_key"])
    except:
        pass
    await db.voice_analyses.delete_one(tenant_filter(user, {"analysis_id": analysis_id}))
    return {"ok": True}

@api_router.get("/voice/audio/{analysis_id}")
async def voice_download(analysis_id: str, user: User = Depends(get_current_user)):
    require_permission(user, "clinical")
    doc = await db.voice_analyses.find_one(tenant_filter(user, {"analysis_id": analysis_id}), {"_id": 0})
    if not doc:
        raise HTTPException(status_code=404)
    data = get_storage().read_bytes(doc["storage_key"])
    return Response(content=data, media_type=doc.get("content_type", "application/octet-stream"))

@api_router.get("/voice_analysis")
async def get_voice_analysis_history(patient_id: str, user: User = Depends(get_current_user)):
    require_permission(user, "clinical")
    await verify_patient_ownership(patient_id, user)
    history = await db.voice_analyses.find(tenant_filter(user, {"patient_id": patient_id})).sort("created_at", -1).to_list(100)
    formatados = []
    for h in history:
        m = h.get("metrics") or {}
        formatados.append({
            "id": str(h["_id"]),
            "date": h.get("created_at", "Data N/I")[:10],
            "f0": f"{round(m.get('f0_mean_hz') or 0, 2)} Hz",
            "jitter": f"{round(m.get('jitter_local_pct') or 0, 2)}%",
            "shimmer": f"{round(m.get('shimmer_local_pct') or 0, 2)}%",
            "nhr": str(round(m.get('nhr') or 0, 4)),
            "status": "Analisado",
            "obs": h.get("notes") or "Análise processada pelo laboratório vocal."
        })
    await log_audit_access(user, "VISUALIZOU_HISTORICO_VOICE_LAB", patient_id)
    return formatados

@api_router.get("/voice_analysis/compare")
async def compare_voice_analyses(id1: str, id2: str, user: User = Depends(get_current_user)):
    require_permission(user, "clinical")
    async def _get(aid):
        doc = await db.voice_analyses.find_one(
            tenant_filter(user, {"analysis_id": aid}))
        if not doc:
            try:
                doc = await db.voice_analyses.find_one(
                    tenant_filter(user, {"_id": ObjectId(aid)}))
            except Exception:
                doc = None
        return doc
    doc1, doc2 = await _get(id1), await _get(id2)
    if not doc1 or not doc2:
        raise HTTPException(status_code=404, detail="Uma das análises não foi encontrada.")
    if doc1.get("patient_id") != doc2.get("patient_id"):
        raise HTTPException(status_code=400, detail="Análises de pacientes diferentes não são comparáveis.")
    docs = sorted([doc1, doc2], key=lambda x: str(x.get("created_at", "")))
    old_doc, new_doc = docs[0], docs[1]
    m_old, m_new = old_doc.get("metrics") or {}, new_doc.get("metrics") or {}

    def calc_evolution(old_v, new_v, is_lower_better=True):
        if old_v is None or new_v is None:
            return {"percentual": "N/A", "status": "neutro"}
        diff = new_v - old_v
        pct = (diff / abs(old_v)) * 100 if old_v != 0 else 0
        if diff < 0: status = "melhora" if is_lower_better else "piora"
        elif diff > 0: status = "piora" if is_lower_better else "melhora"
        else: status = "estavel"
        return {"percentual": f"{'+' if diff > 0 else ''}{pct:.1f}%", "status": status}

    # Apenas métricas realmente medidas; ausente = None (nunca valor inventado).
    KEYS = {
        "duracao": ("duration_sec", False), "f0": ("f0_mean_hz", False),
        "f0_desvio": ("f0_std_hz", True), "jitter": ("jitter_local_pct", True),
        "shimmer": ("shimmer_local_pct", True), "hnr": ("hnr_db", False),
        "intensidade": ("intensity_db", False), "cpp": ("cpp_db", False),
    }
    evolucao = {k: calc_evolution(m_old.get(src), m_new.get(src), lower)
                for k, (src, lower) in KEYS.items()}
    def _metrics(m):
        return {k: (round(m[src], 2) if isinstance(m.get(src), (int, float)) else None)
                for k, (src, _l) in KEYS.items()}
    return {
        "date_old": str(old_doc.get("created_at", "Data N/I"))[:10],
        "date_new": str(new_doc.get("created_at", "Data N/I"))[:10],
        "metrics_old": _metrics(m_old), "metrics_new": _metrics(m_new),
        "evolution": evolucao,
    }

KNOWN_CHALLENGE_TYPES = {
    "vogal_a_prolongada", "relacao_s_z", "metodo_lsvt_loud", "terapia_lax_vox",
    "fonacao_reversa", "boca_chiusa", "trinado_labios", "glissando_sirene",
    "messa_di_voce", "leitura_sobrearticulada", "fricativas_marcadas", "voo_do_aviao",
}

@api_router.get("/voice/challenges/catalog")
async def voice_challenges_catalog(user: User = Depends(get_current_user)):
    require_permission(user, "clinical")
    catalog = await db.challenges.find({"$and": [
        {"$or": [{"clinic_id": tenant_id(user)},
                 {"clinic_id": {"$exists": False}}, {"clinic_id": None}]},
        {"$or": [{"owner_user_id": tenant_id(user)},
                 {"owner_user_id": {"$exists": False}}, {"owner_user_id": None}]},
    ]}).to_list(length=100)
    for c in catalog:
        c["_id"] = str(c["_id"])
    return catalog

@api_router.post("/voice/challenges/attempt")
async def voice_challenge_attempt(
    file: UploadFile = File(...),
    patient_id: str = Form(...),
    challenge_type: str = Form(...),
    challenge_title: str = Form("Desafio Vocal"),
    notes: Optional[str] = Form(None),
    user: User = Depends(get_current_user),
):
    require_permission(user, "clinical")
    # Tipos válidos = ids do catálogo do frontend (VoiceChallenges.jsx).
    # Sem isto, qualquer string era aceita e gravada como desafio.
    if challenge_type not in KNOWN_CHALLENGE_TYPES:
        raise HTTPException(status_code=400, detail="Tipo de desafio vocal desconhecido.")
    pat = await verify_patient_ownership(patient_id, user)
    data = await file.read()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Arquivo maior que 25 MB.")
    attempt_id = f"ch_{uuid.uuid4().hex[:14]}"
    storage_key = f"challenges/{tenant_id(user)}/{patient_id}/{attempt_id}.wav"
    storage = get_storage()
    storage.save_bytes(storage_key, data)
    result = analyze_challenge(storage.local_path(storage_key), challenge_type)
    doc = {
        "clinic_id": tenant_id(user),
        "attempt_id": attempt_id, "owner_user_id": tenant_id(user),
        "patient_id": patient_id, "patient_name": pat.get("name", "Paciente"),
        "challenge_type": challenge_type, "challenge_title": challenge_title,
        "notes": notes, "storage_key": storage_key, "storage_backend": storage.kind,
        "duration_sec": result.get("duration_sec"), "metrics": result.get("metrics"),
        "task_metrics": result.get("task_metrics"), "evaluation": result.get("evaluation"),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.voice_challenges.insert_one(doc)
    doc.pop("_id", None)
    return doc

@api_router.get("/voice/challenges/attempts")
async def list_challenge_attempts(patient_id: Optional[str] = None, user: User = Depends(get_current_user)):
    require_permission(user, "clinical")
    if patient_id:
        await verify_patient_ownership(patient_id, user)
    q = tenant_filter(user, {"patient_id": patient_id} if patient_id else None)
    return await db.voice_challenges.find(q, {"_id": 0}).sort("created_at", -1).to_list(300)


# ==========================================
# 7. EQUIPE, TEMPLATES, DIÁRIOS E PORTAL DO PACIENTE
# ==========================================
@api_router.get("/team")
async def get_team(user: User = Depends(get_current_user)):
    require_doctor(user)
    members = await db.team.find(tenant_filter(user)).to_list(100)
    for m in members:
        m["_id"] = str(m["_id"])
        m.pop("password", None); m.pop("password_hash", None); m.pop("invite_token", None)
    return members

@api_router.post("/team")
async def add_team_member(payload: dict, user: User = Depends(get_current_user)):
    require_doctor(user)
    doc = {k: payload.get(k) for k in ("name", "email", "role", "permissions", "phone")}
    doc["clinic_id"] = tenant_id(user)
    doc["owner_user_id"] = tenant_id(user)
    doc["id"] = f"team_{uuid.uuid4().hex[:8]}"
    doc["status"] = "Pendente (Aguardando Senha)"
    doc["isOwner"] = False
    doc["invite_token"] = uuid.uuid4().hex
    doc["invite_expires_at"] = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()
    await db.team.insert_one(doc)
    doc.pop("_id", None)
    return doc

@api_router.delete("/team/{member_id}")
async def delete_team_member(member_id: str, user: User = Depends(get_current_user)):
    require_doctor(user)
    await db.team.delete_one(tenant_filter(user, {"id": member_id}))
    await db.user_sessions.delete_many({"user_id": member_id})
    return {"status": "success"}

@api_router.patch("/team/{member_id}")
async def update_team_member(member_id: str, payload: dict, user: User = Depends(get_current_user)):
    """Edita membro da equipe e suas permissões (só o titular).

    `permissions` é mesclado flag a flag (agenda/clinical/financial,
    booleanos); vale já na próxima requisição da secretária, pois a
    sessão relê o membro da equipe a cada chamada.
    """
    require_doctor(user)
    existing = await db.team.find_one(tenant_filter(user, {"id": member_id}))
    if not existing:
        raise HTTPException(status_code=404, detail="Membro da equipe não encontrado.")
    updates = {k: payload[k] for k in ("name", "email", "phone", "role") if k in payload}
    if "permissions" in payload:
        perms = payload["permissions"]
        if not isinstance(perms, dict) or any(
                k not in ("agenda", "clinical", "financial") or not isinstance(v, bool)
                for k, v in perms.items()):
            raise HTTPException(
                status_code=400,
                detail="permissions deve conter apenas agenda/clinical/financial booleanos.")
        updates["permissions"] = {**(existing.get("permissions") or {}), **perms}
    if updates:
        await db.team.update_one(
            tenant_filter(user, {"id": member_id}), {"$set": updates})
    updated = await db.team.find_one(tenant_filter(user, {"id": member_id}))
    updated["_id"] = str(updated["_id"])
    for secret in ("password", "password_hash", "invite_token"):
        updated.pop(secret, None)
    return updated

@api_router.post("/team/setup")
async def setup_team_member(payload: dict):
    token = payload.get("token")
    password = str(payload.get("password") or "")
    if len(password) < 8:
        raise HTTPException(status_code=400, detail="Senha deve ter ao menos 8 caracteres.")
    member = await db.team.find_one({"invite_token": token}) if token else None
    if not member or (member.get("invite_expires_at")
                      and member["invite_expires_at"] < datetime.now(timezone.utc).isoformat()):
        raise HTTPException(status_code=400, detail="Token inválido ou expirado. Peça ao titular um novo convite.")
    await db.team.update_one(
        {"_id": member["_id"]},
        {"$set": {
            "cpf": payload.get("cpf"),
            "phone": payload.get("phone"),
            "password_hash": hash_password(password),
            "status": "Ativo",
            "invite_token": None,
            "invite_expires_at": None,
        }, "$unset": {"password": ""}}
    )
    return {"status": "success", "message": "Conta ativada com sucesso."}


@api_router.get("/settings")
async def get_settings(user: User = Depends(get_current_user)):
    # Inclui assinatura/logo da clínica: só o titular (UI já é master-only).
    require_doctor(user)
    settings = await db.settings.find_one(tenant_filter(user))
    if not settings:
        return {"watermark": True, "logo_url": None, "signature_url": None, "icp_active": False}
    settings["_id"] = str(settings["_id"])
    return settings

@api_router.post("/settings")
async def update_settings(payload: dict, user: User = Depends(get_current_user)):
    # Configurações da clínica são do titular (UI já é master-only); sem isto
    # até um paciente logado sobrescrevia as configurações da clínica.
    require_doctor(user)
    payload.pop("clinic_id", None); payload.pop("owner_user_id", None)
    payload["clinic_id"] = tenant_id(user); payload["owner_user_id"] = tenant_id(user)
    await db.settings.update_one(tenant_filter(user), {"$set": payload}, upsert=True)
    return {"status": "success"}

@api_router.get("/templates")
async def get_templates(user: User = Depends(get_current_user)):
    require_permission(user, "clinical")
    templates = await db.templates.find(tenant_filter(user)).to_list(100)
    for t in templates:
        t["_id"] = str(t["_id"])
    return templates

@api_router.post("/templates")
async def add_template(payload: dict, user: User = Depends(get_current_user)):
    require_permission(user, "clinical")
    doc = payload.copy()
    doc["clinic_id"] = tenant_id(user)
    doc["owner_user_id"] = tenant_id(user)
    doc["id"] = f"tpl_{uuid.uuid4().hex[:8]}"
    doc["active"] = True
    await db.templates.insert_one(doc)
    doc.pop("_id", None)
    return doc


@api_router.get("/patients/{patient_id}/private-note")
async def get_private_note(patient_id: str, user: User = Depends(get_current_user)):
    require_roles(user, "doctor")
    patient = await verify_patient_ownership(patient_id, user)
    doc = await db.private_notes.find_one(
        tenant_filter(user, {"patient_id": patient_id}), {"_id": 0})
    if doc:
        return {"note": decrypt_secret(doc["note_enc"]) or ""}
    # Legado: nota antiga em patients.notes (texto puro) segue legível
    # por este endpoint até ser salva de novo (aí vai criptografada).
    return {"note": patient.get("notes") or ""}

@api_router.put("/patients/{patient_id}/private-note")
async def save_private_note(patient_id: str, payload: dict, user: User = Depends(get_current_user)):
    require_doctor(user)
    await verify_patient_ownership(patient_id, user)
    await db.private_notes.update_one(
        tenant_filter(user, {"patient_id": patient_id}),
        {"$set": {"patient_id": patient_id, "clinic_id": tenant_id(user),
                  "owner_user_id": tenant_id(user),
                  "note_enc": encrypt_secret(str(payload.get("note", ""))),
                  "updated_at": datetime.now(timezone.utc).isoformat()}},
        upsert=True)
    return {"ok": True}

@api_router.get("/patients/{patient_id}/diaries")
async def get_patient_diaries_history(patient_id: str, user: User = Depends(get_current_user)):
    require_permission(user, "clinical")
    patient = await verify_patient_ownership(patient_id, user)
    email_clean = (patient.get("email") or "").strip().lower()
    if not email_clean:
        return []
    cursor = db.patient_records.find(tenant_filter(user,
        {"patient_id": patient_id, "type": "diary_submitted"})).sort("timestamp", -1)
    respostas = await cursor.to_list(100)
    for r in respostas:
        r["_id"] = str(r["_id"])
        r["id"] = str(r["_id"])
    return respostas

# ==========================================
# 8. AUDIT LOGS (HISTÓRICO DE ATIVIDADES)   
# ==========================================
@api_router.get("/audit-logs")
async def get_system_audit_logs(
    category: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 150,
    user: User = Depends(get_current_user)
):
    """Retorna todo o histórico de atividades da clínica de forma legível."""
    require_doctor(user)
    return await fetch_formatted_audit_logs(user, category, search, limit)


# ==========================================
# 9. REGISTRO DE ROTAS E CORS MIDDLEWARE ÚNICO
# ==========================================
app.include_router(api_router)

_cors_origins = [o.strip() for o in os.getenv(
    "CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Admin-Key"],
    expose_headers=["Content-Disposition"],
)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()