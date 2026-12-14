"""Google OAuth 2.0 (authorization code flow + PKCE) — implementação própria.

Sem provedor intermediário: o backend redireciona para o Google, troca o
`code` por tokens server-side, verifica o `id_token` no endpoint oficial do
Google (assinatura/audiência/expiração) e confere `nonce`/`email_verified`
antes de criar a sessão da clínica (cookie HttpOnly existente).

Configuração (env):
    GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, GOOGLE_REDIRECT_URI
        GOOGLE_REDIRECT_URI deve apontar para GET /api/auth/google/callback
        deste backend e estar registrada no Google Cloud Console.
    FRONTEND_URL
        Origem do frontend para onde o callback redireciona após o login
        (fallback: primeira origem de CORS_ORIGINS).
"""
import base64
import hashlib
import os
import secrets
import time
from typing import Optional
from urllib.parse import urlencode, urlparse

import httpx

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_TOKENINFO_URL = "https://oauth2.googleapis.com/tokeninfo"
GOOGLE_USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"
GOOGLE_ISSUERS = {"accounts.google.com", "https://accounts.google.com"}


class GoogleOAuthError(Exception):
    """Erro de OAuth com código estável para o frontend (?auth_error=...)."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def google_config() -> Optional[dict]:
    cfg = {
        "client_id": os.getenv("GOOGLE_CLIENT_ID", "").strip(),
        "client_secret": os.getenv("GOOGLE_CLIENT_SECRET", "").strip(),
        "redirect_uri": os.getenv("GOOGLE_REDIRECT_URI", "").strip(),
    }
    return cfg if all(cfg.values()) else None


def frontend_url() -> str:
    url = os.getenv("FRONTEND_URL", "").strip().rstrip("/")
    if url:
        return url
    origins = [o.strip().rstrip("/") for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]
    return origins[0] if origins else "http://localhost:3000"


def safe_next(next_path: Optional[str], default: str = "/dashboard") -> str:
    """Só aceita caminho relativo interno (anti open-redirect)."""
    if not next_path or not isinstance(next_path, str):
        return default
    candidate = next_path.strip()
    if not candidate.startswith("/") or candidate.startswith("//") or "\\" in candidate:
        return default
    parsed = urlparse(candidate)
    if parsed.scheme or parsed.netloc:
        return default
    return candidate


def make_pkce() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(64)[:96]
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return verifier, challenge


def build_authorize_url(cfg: dict, state: str, nonce: str, code_challenge: str) -> str:
    params = {
        "client_id": cfg["client_id"],
        "redirect_uri": cfg["redirect_uri"],
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "nonce": nonce,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
        "prompt": "select_account",
    }
    return f"{GOOGLE_AUTH_URL}?{urlencode(params)}"


async def exchange_code(cfg: dict, code: str, code_verifier: str) -> dict:
    async with httpx.AsyncClient(timeout=15) as hc:
        r = await hc.post(GOOGLE_TOKEN_URL, data={
            "code": code,
            "client_id": cfg["client_id"],
            "client_secret": cfg["client_secret"],
            "redirect_uri": cfg["redirect_uri"],
            "grant_type": "authorization_code",
            "code_verifier": code_verifier,
        })
    if r.status_code != 200:
        raise GoogleOAuthError("google_token_exchange")
    tokens = r.json()
    if not tokens.get("id_token") or not tokens.get("access_token"):
        raise GoogleOAuthError("google_token_exchange")
    return tokens


def validate_id_token_claims(cfg: dict, claims: dict, expected_nonce: str) -> dict:
    """Valida claims já verificadas criptograficamente pelo Google (tokeninfo)."""
    if claims.get("aud") != cfg["client_id"]:
        raise GoogleOAuthError("google_audience")
    if claims.get("iss") not in GOOGLE_ISSUERS:
        raise GoogleOAuthError("google_issuer")
    try:
        exp = int(claims.get("exp", 0))
    except (TypeError, ValueError):
        exp = 0
    if exp <= int(time.time()):
        raise GoogleOAuthError("google_expired")
    if expected_nonce and claims.get("nonce") != expected_nonce:
        raise GoogleOAuthError("google_nonce")
    email = str(claims.get("email", "")).strip().lower()
    if not email or str(claims.get("email_verified", "")).lower() not in {"true", "1"}:
        raise GoogleOAuthError("google_email_unverified")
    if not claims.get("sub"):
        raise GoogleOAuthError("google_subject")
    return {**claims, "email": email}


async def verify_id_token(cfg: dict, id_token: str, expected_nonce: str) -> dict:
    # tokeninfo valida assinatura, audiência e expiração no servidor do Google.
    async with httpx.AsyncClient(timeout=15) as hc:
        r = await hc.get(GOOGLE_TOKENINFO_URL, params={"id_token": id_token})
    if r.status_code != 200:
        raise GoogleOAuthError("google_id_token")
    return validate_id_token_claims(cfg, r.json(), expected_nonce)


async def fetch_userinfo(access_token: str, expected_sub: str) -> dict:
    async with httpx.AsyncClient(timeout=15) as hc:
        r = await hc.get(GOOGLE_USERINFO_URL,
                         headers={"Authorization": f"Bearer {access_token}"})
    if r.status_code != 200:
        raise GoogleOAuthError("google_userinfo")
    info = r.json()
    if info.get("sub") != expected_sub:
        raise GoogleOAuthError("google_subject_mismatch")
    return info
