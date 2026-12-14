#!/usr/bin/env python3
"""Falha se VERSION, backend, frontend/package.json e a constante do
frontend divergirem. Uso: python3 scripts/check_version_sync.py"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
version = (ROOT / "VERSION").read_text().strip()
checks = {
    "frontend/package.json": json.loads((ROOT / "frontend/package.json").read_text())["version"],
    "frontend/package-lock.json": json.loads((ROOT / "frontend/package-lock.json").read_text())["version"],
}
for label, path, pattern in [
    ("backend/version.py fallback", ROOT / "backend/version.py", r'_FALLBACK_VERSION = "([^"]+)"'),
    ("frontend/src/constants/version.js", ROOT / "frontend/src/constants/version.js", r'APP_VERSION = "([^"]+)"'),
]:
    m = re.search(pattern, path.read_text())
    checks[label] = m.group(1) if m else None

bad = {k: v for k, v in checks.items() if v != version}
if bad:
    print(f"VERSION={version} diverge de: {bad}", file=sys.stderr)
    sys.exit(1)
print(f"version sync OK: {version} ({', '.join(checks)})")
