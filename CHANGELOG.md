# Changelog

Todas as mudanças relevantes do VoxIntelligence. A versão atual vive no
arquivo `VERSION` (fonte única; sincronia verificada por
`scripts/check_version_sync.py`).

## 0.9.0-beta — Beta Fechado (2026-12-14)

Hardening de lançamento: o produto sai da plataforma onde foi prototipado e
passa a rodar só com infraestrutura própria, ainda em beta fechado por convite.

### Removido
- Dependências e artefatos da plataforma de prototipação: cron/webhooks
  `.emergent/`, identidade `.gitconfig`, pacote de visual-edits
  (package.json/lock + craco), protocolo de testes (`test_result.md`,
  `test_reports/`) e referências em testIds/PRD.
- OAuth intermediado por terceiros (auth/demobackend) e a página
  AuthCallback baseada em `session_id` no hash.
- Nenhum tracker de analytics (PostHog ou similar) no frontend/backend.

### Adicionado
- **Login Google próprio**: OAuth 2.0 authorization code + PKCE (S256),
  state de uso único + nonce, verificação server-side do `id_token` e
  cross-check de `sub` no userinfo. Mantém o gate do beta fechado (usuário
  existente, paciente pelo e-mail ou convite válido do portal) e a sessão
  da clínica em cookie HttpOnly. Configuração via `GOOGLE_CLIENT_ID`,
  `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI` e `FRONTEND_URL`; sem elas,
  o botão fica desabilitado ("Google em breve — use e-mail/senha").
- **Versionamento**: `VERSION` = `0.9.0-beta` como fonte única, espelhada
  em backend (`backend/version.py`), `frontend/package.json` e
  `frontend/src/constants/version.js`, com checagem de sincronia.
- Rótulo visível **"Beta Fechado · v0.9.0-beta"** na landing, no login, na
  sidebar do app e no rodapé do portal do paciente.
- Endpoints `GET /api/health` e `GET /api/version` retornando
  `version`, `beta` e `channel`.

### Alterado
- Testes de CORS esperam apenas origens explícitas de `CORS_ORIGINS`
  (sem regex de preview).
- AuthContext confirma a sessão no servidor a cada carga (cobre o retorno
  do OAuth e evita usuário obsoleto no navegador).
