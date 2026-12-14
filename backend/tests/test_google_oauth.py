"""Unit tests for the self-hosted Google OAuth helpers (no network)."""
import base64
import hashlib
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

import google_oauth as go

CFG = {"client_id": "cid.apps.googleusercontent.com",
       "client_secret": "secret",
       "redirect_uri": "https://api.example.com/api/auth/google/callback"}


def test_config_requires_all_env(monkeypatch):
    for k in ("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GOOGLE_REDIRECT_URI"):
        monkeypatch.delenv(k, raising=False)
    assert go.google_config() is None
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "cid")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "sec")
    assert go.google_config() is None
    monkeypatch.setenv("GOOGLE_REDIRECT_URI", "https://api.example.com/api/auth/google/callback")
    assert go.google_config()["client_id"] == "cid"


def test_pkce_challenge_is_s256_of_verifier():
    verifier, challenge = go.make_pkce()
    expected = base64.urlsafe_b64encode(
        hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    assert challenge == expected and len(verifier) >= 43


def test_authorize_url_has_state_nonce_pkce():
    url = go.build_authorize_url(CFG, "state123", "nonce456", "challenge789")
    assert url.startswith("https://accounts.google.com/o/oauth2/v2/auth?")
    for fragment in ("response_type=code", "state=state123", "nonce=nonce456",
                     "code_challenge=challenge789", "code_challenge_method=S256",
                     "scope=openid+email+profile"):
        assert fragment in url


def test_safe_next_blocks_open_redirect():
    assert go.safe_next("/portal/join?token=abc") == "/portal/join?token=abc"
    assert go.safe_next("https://evil.example.com") == "/dashboard"
    assert go.safe_next("//evil.example.com") == "/dashboard"
    assert go.safe_next("/\\evil") == "/dashboard"
    assert go.safe_next(None) == "/dashboard"
    assert go.safe_next("") == "/dashboard"


def _claims(**over):
    base = {"aud": CFG["client_id"], "iss": "https://accounts.google.com",
            "exp": str(int(time.time()) + 3600), "nonce": "n1",
            "email": "Doc@Example.com", "email_verified": "true", "sub": "123"}
    base.update(over)
    return base


def test_validate_claims_ok_normalizes_email():
    claims = go.validate_id_token_claims(CFG, _claims(), "n1")
    assert claims["email"] == "doc@example.com"


@pytest.mark.parametrize("over,code", [
    ({"aud": "other"}, "google_audience"),
    ({"iss": "https://evil.example.com"}, "google_issuer"),
    ({"exp": str(int(time.time()) - 10)}, "google_expired"),
    ({"nonce": "wrong"}, "google_nonce"),
    ({"email_verified": "false"}, "google_email_unverified"),
    ({"email": ""}, "google_email_unverified"),
    ({"sub": ""}, "google_subject"),
])
def test_validate_claims_rejects(over, code):
    with pytest.raises(go.GoogleOAuthError) as exc:
        go.validate_id_token_claims(CFG, _claims(**over), "n1")
    assert exc.value.code == code
