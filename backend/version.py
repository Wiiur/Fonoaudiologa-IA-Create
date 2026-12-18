"""Versão única do produto: arquivo VERSION na raiz do repo.

O fallback constante existe porque a imagem Docker do backend copia só
backend/; scripts/check_version_sync.py garante que VERSION, este fallback,
frontend/package.json e frontend/src/constants/version.js nunca divirjam.
"""
from pathlib import Path

_FALLBACK_VERSION = "0.12.1-beta"

def _read_version() -> str:
    try:
        value = (Path(__file__).resolve().parent.parent / "VERSION").read_text().strip()
        return value or _FALLBACK_VERSION
    except OSError:
        return _FALLBACK_VERSION

APP_VERSION = _read_version()
IS_BETA = "beta" in APP_VERSION
BETA_LABEL = "Beta Fechado"
VERSION_LABEL = f"{BETA_LABEL} · v{APP_VERSION}" if IS_BETA else f"v{APP_VERSION}"
