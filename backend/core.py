import os
import re
import uuid
import hashlib
import hmac
import secrets
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Optional, Literal
from dotenv import load_dotenv
from fastapi import HTTPException, Cookie, Header
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel, Field

try:
    import bcrypt
except ImportError:  # pragma: no cover
    bcrypt = None

# ==========================================
# 1. VARIÁVEIS DE AMBIENTE E BANCO DE DADOS
# ==========================================
ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

APP_ENV = os.getenv("APP_ENV", "production").lower()
IS_DEV = APP_ENV in {"development", "dev", "local", "test"}

ASAAS_API_URL = os.getenv("ASAAS_API_URL", os.getenv("ASAAS_BASE_URL", "https://sandbox.asaas.com/api/v3"))
ASAAS_API_KEY = os.getenv("ASAAS_API_KEY", "")
OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY")
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY")

# Sem default: se não estiver configurada, rotas admin ficam desabilitadas (503).
# O valor antigo que estava no código deve ser considerado comprometido e rotacionado.
ADMIN_SECRET_KEY = os.getenv("ADMIN_SECRET_KEY", "")
# Bypass de desenvolvimento: desligado por padrão e só funciona fora de produção.
ALLOW_DEV_BYPASS = IS_DEV and os.getenv("ALLOW_DEV_BYPASS", "false").lower() == "true"

mongo_url = os.environ.get("MONGO_URL", "mongodb://localhost:27017")
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ.get("DB_NAME", "fono_db")]

def hash_password(password: str) -> str:
    """Hash de senha com bcrypt (salt aleatório, custo adaptativo)."""
    if bcrypt is None:
        raise RuntimeError("bcrypt não instalado; impossível armazenar senha com segurança")
    return bcrypt.hashpw(password.encode("utf-8")[:72], bcrypt.gensalt(rounds=12)).decode("utf-8")

def verify_password(password: str, stored: Optional[str]) -> bool:
    """Verifica bcrypt e, só para migração, o SHA-256 legado sem salt."""
    if not password or not stored:
        return False
    if stored.startswith(("$2a$", "$2b$", "$2y$")):
        if bcrypt is None:
            return False
        try:
            return bcrypt.checkpw(password.encode("utf-8")[:72], stored.encode("utf-8"))
        except ValueError:
            return False
    legacy = hashlib.sha256(password.encode("utf-8")).hexdigest()
    return hmac.compare_digest(legacy, stored)

def password_needs_rehash(stored: Optional[str]) -> bool:
    return bool(stored) and not stored.startswith(("$2a$", "$2b$", "$2y$"))

def hash_token(token: str) -> str:
    """Tokens de sessão são aleatórios de alta entropia; guardamos só o hash."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()

def new_session_token() -> str:
    return f"sess_{secrets.token_urlsafe(32)}"

def encrypt_secret(value: Optional[str]) -> Optional[str]:
    """Criptografa segredos em repouso (Fernet). Requer ENCRYPTION_KEY em produção."""
    if not value:
        return value
    key = os.getenv("ENCRYPTION_KEY", "")
    if not key:
        if not IS_DEV:
            raise RuntimeError("ENCRYPTION_KEY não configurada; recusando guardar segredo em texto puro")
        return value
    from cryptography.fernet import Fernet
    return "enc:" + Fernet(key.encode()).encrypt(value.encode()).decode()

def decrypt_secret(value: Optional[str]) -> Optional[str]:
    if not value or not value.startswith("enc:"):
        return value
    key = os.getenv("ENCRYPTION_KEY", "")
    if not key:
        raise RuntimeError("ENCRYPTION_KEY necessária para ler segredo criptografado")
    from cryptography.fernet import Fernet
    return Fernet(key.encode()).decrypt(value[4:].encode()).decode()

def email_query(email: str) -> dict:
    return {"$regex": f"^{re.escape(email.strip().lower())}$", "$options": "i"}

# ==========================================
# 2. MODELO DE USUÁRIO, TENANT (CLÍNICA) E AUTENTICAÇÃO
# ==========================================
class User(BaseModel):
    user_id: str
    email: str
    name: str
    picture: Optional[str] = None
    role: str = "doctor"
    # Tenant: toda clínica é um namespace isolado. Para o titular, clinic_id
    # nasce igual ao user_id; equipe/pacientes herdam o clinic_id do titular.
    clinic_id: Optional[str] = None
    owner_user_id: Optional[str] = None
    patient_id: Optional[str] = None
    status: Optional[str] = None
    crfa_number: Optional[str] = None
    crfa_state: Optional[str] = None
    professional_name: Optional[str] = None
    # Permissões da equipe (secretária): agenda/clinical/financial. Sem isto
    # /auth/me descartava as permissões e a secretária ficava só no dashboard.
    permissions: Optional[dict] = None
    isOwner: bool = False
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

def tenant_id(user: "User") -> str:
    return user.clinic_id or user.owner_user_id or user.user_id

def tenant_filter(user: "User", extra: Optional[dict] = None) -> dict:
    """Filtro obrigatório, fail-closed, de isolamento entre clínicas.

    Um documento só é visível quando TODOS os campos de tenant presentes
    apontam para esta clínica e pelo menos um deles está presente:
    - novo: clinic_id == owner_user_id == tenant;
    - legado: só clinic_id ou só owner_user_id, igual ao tenant;
    - clinic_id de uma clínica + owner_user_id de outra (registro
      inconsistente/corrompido): invisível para AS DUAS até a migração de
      reparo (scripts/migrate_tenants.py). O filtro antigo era um $or puro,
      então esse documento vazava para as duas clínicas — era assim que
      paciente (inclusive inativo) de uma clínica aparecia em outra.
    - sem nenhum campo de tenant: invisível para todos (quarentena).
    """
    tid = tenant_id(user)
    scope = {"$and": [
        {"$or": [{"clinic_id": tid}, {"owner_user_id": tid}]},
        {"$or": [{"clinic_id": tid}, {"clinic_id": {"$exists": False}},
                 {"clinic_id": None}, {"clinic_id": ""}]},
        {"$or": [{"owner_user_id": tid}, {"owner_user_id": {"$exists": False}},
                 {"owner_user_id": None}, {"owner_user_id": ""}]},
    ]}
    if extra:
        return {"$and": [extra, scope]}
    return scope

def stamp_tenant(doc: dict, user: "User") -> dict:
    """Carimba o tenant FORÇANDO os dois campos (nunca setdefault).

    Se o payload trouxer clinic_id/owner_user_id de outra clínica, eles são
    sobrescritos — documento novo nunca nasce inconsistente nem plantado
    na clínica de outro doutor.
    """
    doc["clinic_id"] = tenant_id(user)
    doc["owner_user_id"] = tenant_id(user)
    return doc

def require_roles(user: "User", *roles: str) -> None:
    if user.role not in roles:
        raise HTTPException(status_code=403, detail="Permissão insuficiente para esta ação.")

# ==========================================
# PERMISSÕES POR PAPEL (P0.9 — aplicadas na API, não só no frontend)
# ==========================================
# Modelo (espelha as flags da UI em Settings/App.js):
#   doctor ......... acesso total à própria clínica.
#   secretary ...... só as flags concedidas em `permissions`
#                    (agenda / clinical / financial). Flag ausente ou
#                    falsa = sem acesso (default-deny): em especial,
#                    secretária NÃO acessa prontuário (clinical) por padrão.
#                    `isOwner=True` (equipe proprietária) equivale ao titular,
#                    como já fazia o frontend (`isMaster`).
#   patient ........ nenhum endpoint da clínica; só /portal/* (dados do
#                    próprio vínculo) e /patients/link (convite).
#   unassigned ..... só onboarding (/auth/me, /auth/role, /auth/profile).
# O isolamento entre clínicas (tenant_filter) continua valendo por cima
# destas checagens: permissão nunca cruza tenant.
PERMISSION_FLAGS = ("agenda", "clinical", "financial")

_FLAG_LABELS = {
    "agenda": "agenda/pacientes",
    "clinical": "prontuário/clínico",
    "financial": "financeiro",
}

def has_permission(user: "User", flag: str) -> bool:
    if flag not in PERMISSION_FLAGS:
        raise ValueError(f"Flag de permissão desconhecida: {flag!r}")
    if user.role == "doctor" or getattr(user, "isOwner", False):
        return True
    if user.role == "secretary":
        return bool((user.permissions or {}).get(flag))
    return False

def require_permission(user: "User", flag: str) -> None:
    """403 se o usuário não tiver a flag (secretária sem a flag, paciente...)."""
    if not has_permission(user, flag):
        raise HTTPException(
            status_code=403,
            detail=(f"Permissão insuficiente: este recurso exige acesso de "
                    f"{_FLAG_LABELS[flag]}. Peça ao titular da clínica para "
                    f"liberar a permissão '{flag}' em Configurações > Equipe."),
        )

def require_any_permission(user: "User", *flags: str) -> None:
    if not any(has_permission(user, f) for f in flags):
        labels = " ou ".join(_FLAG_LABELS[f] for f in flags)
        raise HTTPException(
            status_code=403,
            detail=f"Permissão insuficiente: este recurso exige acesso de {labels}.",
        )

def require_doctor(user: "User") -> None:
    """Recursos exclusivos do titular (cofre bancário, saque, equipe,
    configurações, nota privada, auditoria, exclusão de paciente...),
    mesmo para secretária com todas as flags."""
    if user.role != "doctor" and not getattr(user, "isOwner", False):
        raise HTTPException(
            status_code=403,
            detail="Acesso restrito ao titular da clínica.",
        )

def _session_expired(session: dict) -> bool:
    exp = session.get("expires_at")
    if not exp:
        return True
    try:
        dt = datetime.fromisoformat(str(exp).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt <= datetime.now(timezone.utc)
    except ValueError:
        return True

async def _user_from_session(token: str) -> Optional[User]:
    session = await db.user_sessions.find_one({"session_token_hash": hash_token(token)}, {"_id": 0})
    if not session:
        # Sessões legadas (token em texto puro): aceita uma vez e migra p/ hash.
        session = await db.user_sessions.find_one({"session_token": token}, {"_id": 0})
        if session:
            await db.user_sessions.update_one(
                {"session_token": token},
                {"$set": {"session_token_hash": hash_token(token)}, "$unset": {"session_token": ""}},
            )
    if not session or _session_expired(session):
        return None
    user_doc = await db.users.find_one({"user_id": session["user_id"]}, {"_id": 0, "password_hash": 0, "password": 0})
    if user_doc:
        if user_doc.get("status") == "blocked":
            return None
        user_doc.setdefault("clinic_id", user_doc.get("owner_user_id") or user_doc["user_id"])
        return User(**user_doc)
    member = await db.team.find_one({"id": session["user_id"]}, {"_id": 0, "password": 0, "password_hash": 0})
    if member and member.get("status") == "Ativo":
        return User(
            user_id=member["id"], email=member.get("email", ""), name=member.get("name", ""),
            role="secretary", clinic_id=member.get("clinic_id") or member.get("owner_user_id"),
            owner_user_id=member.get("owner_user_id"),
            permissions=member.get("permissions") or {},
            isOwner=bool(member.get("isOwner")),
        )
    return None

async def get_current_user(
    session_token: Optional[str] = Cookie(default=None),
    authorization: Optional[str] = Header(default=None),
) -> User:
    token = session_token
    if not token and authorization and authorization.startswith("Bearer "):
        token = authorization.split(" ", 1)[1].strip()
    if token:
        user = await _user_from_session(token)
        if user:
            return user
    if ALLOW_DEV_BYPASS:
        # Somente desenvolvimento local explícito (APP_ENV=development +
        # ALLOW_DEV_BYPASS=true). Nunca em produção.
        return User(user_id="user_dev_local", clinic_id="user_dev_local",
                    role="doctor", email="dev@localhost", name="Dev Local")
    raise HTTPException(status_code=401, detail="Não autenticado. Faça login para continuar.")

# ==========================================
# 3. MÓDULO DE SEGURANÇA, LGPD E AUDITORIA
# ==========================================
def anonymize_text(text: str, patient_name: str = "") -> str:
    if not text:
        return ""
    texto_limpo = str(text)
    texto_limpo = re.sub(r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b", "[CPF_PROTEGIDO]", texto_limpo)
    texto_limpo = re.sub(r"\b(?:\+?55\s?)?(?:\(?\d{2}\)?\s?)?\d{4,5}[-\s]?\d{4}\b", "[TEL_PROTEGIDO]", texto_limpo)
    texto_limpo = re.sub(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,7}\b", "[EMAIL_PROTEGIDO]", texto_limpo)

    if patient_name:
        nome_parts = patient_name.split()
        if nome_parts:
            primeiro_nome = nome_parts[0]
            texto_limpo = re.compile(re.escape(patient_name), re.IGNORECASE).sub("[PACIENTE]", texto_limpo)
            if len(primeiro_nome) > 2:
                texto_limpo = re.compile(re.escape(primeiro_nome), re.IGNORECASE).sub("[PACIENTE]", texto_limpo)

    return texto_limpo

BRT_TZ = timezone(timedelta(hours=-3))

TRADUCAO_LOGS = {
    "VISUALIZOU_FICHA_PACIENTE": ("Prontuário", "Abriu e visualizou a ficha clínica do(a) paciente"),
    "CRIOU_PACIENTE": ("Prontuário", "Cadastrou um(a) novo(a) paciente no sistema:"),
    "EDITOU_PACIENTE": ("Prontuário", "Atualizou os dados cadastrais do(a) paciente"),
    "NOVA_EVOLUCAO_CLINICA": ("Prontuário", "Registrou uma nova evolução clínica na ficha de"),
    "UPLOAD_ANEXO": ("Prontuário", "Anexou um novo exame/documento na ficha de"),
    "DOWNLOAD_ARQUIVO_SIGILOSO": ("Prontuário", "Baixou um arquivo/exame sigiloso do prontuário de"),
    "VISUALIZOU_HISTORICO_VOICE_LAB": ("Prontuário", "Consultou o histórico acústico (Voice Lab) de"),
    "NOVA_ANALISE_VOICE_LAB": ("Prontuário", "Realizou uma nova análise acústica (Praat) no Voice Lab para"),
    "LOGIN_SISTEMA": ("Acesso", "Entrou no sistema (Login realizado com sucesso)"),
    "ATUALIZACAO_COFRE_BANCARIO": ("Configurações", "Atualizou os dados bancários e chave PIX no Cofre Digital"),
    "CADASTRO_CARTAO_ASSINATURA": ("Configurações", "Cadastrou/atualizou o cartão de crédito da assinatura"),
    "REMOCAO_CARTAO_ASSINATURA": ("Configurações", "Removeu o cartão de crédito salvo nas configurações"),
    "BAIXA_MANUAL_COBRANCA": ("Financeiro", "Deu baixa manual (confirmou recebimento) na cobrança"),
    "NOVA_VENDA_FINANCEIRA": ("Financeiro", "Lançou um novo registro financeiro na ficha do(a) paciente"),
    "ACESSO_EXTRATO_FINANCEIRO": ("Financeiro", "Consultou o extrato financeiro na ficha do(a) paciente"),
    "SAQUE_PIX_REALIZADO": ("Financeiro", "Solicitou transferência/saque PIX do Psicobank"),
    "GEROU_PIX_ASAAS": ("Financeiro", "Gerou uma cobrança com QR Code PIX para o(a) paciente"),
    "EMISSAO_IRPF": ("Documentos", "Emitiu um recibo oficial de Imposto de Renda (IRPF) para"),
}

async def log_audit_access(
    user_or_email,
    action: str,
    target: str = "",
    custom_description: str = None,
    owner_user_id: str = None
):
    """Registra tudo o que acontece no sistema em linguagem clara com dia e hora exatos."""
    try:
        now_utc = datetime.now(timezone.utc)
        now_br = now_utc.astimezone(BRT_TZ)

        if hasattr(user_or_email, "email"):
            actor_email = user_or_email.email
            actor_name = getattr(user_or_email, "name", actor_email)
            actor_role_raw = getattr(user_or_email, "role", "doctor")
            resolved_owner_id = owner_user_id or tenant_id(user_or_email)
        else:
            actor_email = str(user_or_email)
            user_doc = await db.users.find_one({"email": actor_email})
            if not user_doc:
                user_doc = await db.team.find_one({"email": actor_email})
            actor_name = (user_doc or {}).get("name") or actor_email
            actor_role_raw = (user_doc or {}).get("role", "doctor")
            resolved_owner_id = owner_user_id or (user_doc or {}).get("owner_user_id") or (user_doc or {}).get("user_id")

        target_display = str(target or "")
        if target_display and (target_display.startswith("pat_") or len(target_display) >= 8):
            # Nome só dentro do próprio tenant: nunca resolver paciente de
            # outra clínica para dentro do log desta.
            pat_query = {"patient_id": target_display}
            if resolved_owner_id:
                pat_query = {"$and": [pat_query,
                    {"$or": [{"clinic_id": resolved_owner_id},
                             {"owner_user_id": resolved_owner_id}]},
                    {"$or": [{"clinic_id": resolved_owner_id},
                             {"clinic_id": {"$exists": False}},
                             {"clinic_id": None}, {"clinic_id": ""}]},
                    {"$or": [{"owner_user_id": resolved_owner_id},
                             {"owner_user_id": {"$exists": False}},
                             {"owner_user_id": None}, {"owner_user_id": ""}]}]}
            pat_doc = await db.patients.find_one(pat_query, {"name": 1})
            if pat_doc and pat_doc.get("name"):
                target_display = pat_doc["name"]

        role_label = "Doutor(a) Titular" if actor_role_raw == "doctor" else "Equipe / Recepção"
        categoria, frase_base = TRADUCAO_LOGS.get(action, ("Sistema", action.replace("_", " ").capitalize()))

        if custom_description:
            descricao_humana = custom_description
        elif target_display and target_display not in ["SISTEMA_FINANCEIRO", "SISTEMA"]:
            descricao_humana = f"{frase_base} {target_display}."
        else:
            descricao_humana = f"{frase_base}."

        log_doc = {
            "log_id": f"log_{now_utc.strftime('%Y%m%d%H%M%S%f')}",
            "owner_user_id": resolved_owner_id,
            "clinic_id": resolved_owner_id,
            "actor_name": actor_name,
            "actor_email": actor_email,
            "actor_role": role_label,
            "category": categoria,
            "action": action,
            "target_name": target_display,
            "description": descricao_humana,
            "date_br": now_br.strftime("%d/%m/%Y"),
            "time_br": now_br.strftime("%H:%M:%S"),
            "timestamp": now_utc.isoformat(),
        }
        await db.audit_logs.insert_one(log_doc)
    except Exception as e:
        print(f"⚠️ Erro ao gravar log de auditoria: {e}")

async def verify_patient_ownership(patient_id: str, current_user: User):
    """Paciente só é acessível dentro da própria clínica (ou pelo próprio paciente)."""
    patient = await db.patients.find_one(
        tenant_filter(current_user, {"$or": [{"patient_id": patient_id}, {"id": patient_id}]})
    )
    if not patient:
        raise HTTPException(status_code=404, detail="Paciente não encontrado.")
    if current_user.role == "patient" and patient.get("linked_user_id") != current_user.user_id:
        raise HTTPException(status_code=404, detail="Paciente não encontrado.")
    return patient

async def fetch_formatted_audit_logs(user, category: str = None, search: str = None, limit: int = 150):
    """Busca e formata os logs de auditoria no fuso horário de Brasília."""
    raw_logs = await db.audit_logs.find(tenant_filter(user)).sort("timestamp", -1).limit(limit).to_list(limit)
    formatted_logs = []

    for item in raw_logs:
        ts_raw = item.get("timestamp", "")
        date_br = item.get("date_br")
        time_br = item.get("time_br")

        if not date_br or not time_br:
            try:
                dt_obj = datetime.fromisoformat(str(ts_raw).replace("Z", "+00:00")).astimezone(BRT_TZ)
                date_br = dt_obj.strftime("%d/%m/%Y")
                time_br = dt_obj.strftime("%H:%M:%S")
            except Exception:
                date_br = str(ts_raw)[:10]
                time_br = str(ts_raw)[11:19]

        action_code = item.get("action", "ACAO_SISTEMA")
        cat_default, frase_default = TRADUCAO_LOGS.get(
            action_code, ("Sistema", action_code.replace("_", " ").capitalize())
        )

        description = (
            item.get("description")
            or item.get("details")
            or f"{frase_default} ({item.get('target') or item.get('patient_id') or 'Sistema'})."
        )

        actor_name = (
            item.get("actor_name")
            or item.get("user_name")
            or item.get("actor_email")
            or item.get("user_email")
            or user.name
        )
        actor_email = item.get("actor_email") or item.get("user_email") or user.email
        actor_role = item.get("actor_role") or "Doutor(a) Titular"
        cat = item.get("category") or cat_default

        if category and category != "Todos" and cat != category:
            continue

        if search:
            termo = search.lower()
            texto_busca = f"{actor_name} {actor_email} {description} {date_br}".lower()
            if termo not in texto_busca:
                continue

        formatted_logs.append({
            "id": str(item.get("log_id") or item.get("_id")),
            "actor_name": actor_name,
            "actor_email": actor_email,
            "actor_role": actor_role,
            "category": cat,
            "action": action_code,
            "description": description,
            "date_br": date_br,
            "time_br": time_br,
            "timestamp": ts_raw
        })

    return formatted_logs