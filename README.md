# VoxIntelligence

**Beta Fechado · v0.9.0-beta** (ver `VERSION` e `CHANGELOG.md`).

SaaS de gestão e acompanhamento fonoaudiológico: agenda, prontuário SOAP,
portal do paciente, atividades, análise acústica vocal (Praat), desafios
vocais, copiloto IA e financeiro (Asaas). Multi-clínica com isolamento por
`clinic_id`.

## Estrutura
- `backend/` — FastAPI + MongoDB (motor). Entrada: `backend/server.py`.
- `frontend/` — React (CRA) + Tailwind + Radix/shadcn.
- `AUDIT-2026-12-14.md` — auditoria de segurança/lançamento e riscos residuais.
- `docs/LEGAL-RISKS-BR-2026-12-14.md` — mapa de riscos legais BR (não é
  aconselhamento jurídico).

## Backend (dev)
```bash
cd backend
python -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
cp .env.example .env   # preencher; nunca commitar .env
APP_ENV=development .venv/bin/uvicorn server:app --reload --port 8000
.venv/bin/python -m pytest tests/test_security_tenancy.py -q
```

## Frontend (dev)
```bash
cd frontend
npm install
REACT_APP_BACKEND_URL=http://localhost:8000 npm start
```

## Produção (checklist mínimo)
- Envs: `APP_ENV=production`, `MONGO_URL`, `CORS_ORIGINS` (origens exatas),
  `FRONTEND_URL`, `GOOGLE_CLIENT_ID`/`GOOGLE_CLIENT_SECRET`/`GOOGLE_REDIRECT_URI`
  (login Google próprio; redirect URI = `https://<backend>/api/auth/google/callback`),
  `ADMIN_SECRET_KEY` (novo, forte), `ENCRYPTION_KEY` (Fernet),
  `ASAAS_API_KEY`, `ASAAS_WEBHOOK_TOKEN`, chaves de IA.
- Migração de tenants: `python backend/scripts/migrate_tenants.py --apply`
  (com backup antes).
- Revisão jurídica/DPO e classificação ANVISA antes de pacientes reais —
  ver `AUDIT-2026-12-14.md`.
