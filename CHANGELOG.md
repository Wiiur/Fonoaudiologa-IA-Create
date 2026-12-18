# Changelog

Todas as mudanças relevantes do VoxIntelligence. A versão atual vive no
arquivo `VERSION` (fonte única; sincronia verificada por
`scripts/check_version_sync.py`).

## 0.12.2-beta — Copiloto conforme + cadeia de IAs gratuitas blindada (2026-12-18)

- Copiloto/Voice Lab/analytics: escopo documental/educacional, recusa
  determinística de diagnóstico/CID/conduta/plano/alta, prompt sem
  identificadores, faixa etária, anonimização.
- Cadeia de fallback gratuita Gemini -> OpenRouter (:free) -> Groq ->
  Cerebras (`backend/ai_providers.py`), fail-closed: só chama provedor
  com opt-in COPILOT_EXTERNAL_AI_ENABLED + aprovação por provedor em
  COPILOT_APPROVED_PROVIDERS + chave; saída conferida antes de exibir;
  sem provedor aprovado, fallback local honesto. Relatórios (llm_provider)
  sob a mesma trava.

## 0.12.1-beta — Isolamento entre clínicas + backup 2x/dia + Voice Lab Praat (2026-12-18)

### Corrigido
- **Paciente de uma clínica aparecendo em outra (inclusive inativo)**:
  o filtro de tenant era `$or` puro (clinic_id OU owner_user_id), então
  documento com os dois campos apontando para clínicas diferentes era
  visível nas duas. Agora é fail-closed em todas as rotas (lista, ficha,
  exportação, portal, catálogo, auditoria): registro inconsistente ou sem
  tenant fica invisível para todas até o reparo
  (`backend/scripts/migrate_tenants.py`, dry-run com contagens, owner vence,
  quarentena sem inventar clínica). `stamp_tenant` força os dois campos.
  Vínculo automático Google só com paciente ativo e único por e-mail.

### Adicionado
- **Backup criptografado 2x/dia** (06:00/18:00 BRT, GitHub Actions):
  AES-256-GCM com chave separada, bucket GCS offsite, manifesto SHA-256 sem
  dado de paciente, retenção 35 dias + mensais 12 meses, restore verificado
  em banco de teste. Sem chave/offsite em produção, não roda. Runbook e
  secrets necessários em `docs/BACKUP.md` (prints em
  `docs/screenshots-tenant-backup-2026-12-18/`).
- **Voice Lab igual ao Praat**: espectrograma real (antes decorativo),
  pitch quebra no silêncio/ruído, picos reais da onda, intensidade
  rotulada 30–100 dB, F1/F2/F3 com cores distintas e pontinhos de
  formante também no silêncio/ruído (padronizado com o Praat), tempo de
  fonação calculado. Validado contra o Praat real 7.0.03 em 5 testes
  (números iguais; provas em `docs/praat-5-testes-2026-12-18/` e
  `docs/praat-comparison-2026-12-18/`). Aprovado pelo Willian em
  2026-12-18.

## 0.12.0-beta — Overhaul de UI: uma identidade só (2026-12-14)

### Alterado
- **Identidade visual única**: a clínica adota o sistema do Portal do
  Paciente (tokens ink/pine/coral/ochre/mist/sage), aposentando o
  terracota/creme, gradientes, glass e ícones/emoji de "IA"
  (Sparkles/BrainCircuit/Bot). Texto mínimo de 12px, contraste AA,
  alvos ≥44px, abas com `role=tab`/`aria-selected`, campos rotulados.
- **Navegação**: sidebar agrupada Clínica × Gestão; no mobile, bottom
  nav (Início/Agenda/Pacientes/Voz/Mais) no lugar do hambúrguer.
- **Nomes únicos**: Faturamento (era Gestão Financeira/Psicobank),
  Copiloto, Análise Vocal × Desafios Vocais, Documentos da clínica ×
  Relatórios do paciente, Fiscal e resumo clínico, Protocolos e
  domínios. Configurações abre em Equipe.
- **Menos duplicação**: removidas "Ações Rápidas" e "Inteligência de
  Negócio" do Início, resumo/avisos e botões mortos da agenda, tooltips
  "O que é esta tela?"; cabeçalho da ficha com 1 ação primária + menu.
- **Landing mobile**: overflow horizontal de 71px corrigido (0px).

### Documentação
- Auditoria BEFORE em `docs/UI-AUDIT-2026-12-14.md`; resultado, tabela
  página a página e pares antes/depois das 36 telas em
  `docs/UI-OVERHAUL-2026-12-14.md` (72 prints AFTER).

## 0.11.0-beta — Editor de relatórios real (2026-12-14)

### Corrigido
- A "IA" do relatório era simulada (template fixo inventando disfonia/conduta,
  revisão com 4 palavras hardcoded, exportação em texto puro renomeada).
  Removida e substituída por integração real.

### Adicionado
- **Corrigir escrita** com escolha de modo: só ortografia/pontuação/espaçamento
  ou também melhorar a redação. Motor local pt-BR por regras (funciona sem
  chave) + seam LLM opcional via `LLM_API_KEY`/`LLM_BASE_URL`/`LLM_MODEL`
  (fallback `OPENROUTER_API_KEY`/`GEMINI_API_KEY`); a origem é sempre rotulada.
- **Sugestões uma a uma**: original → sugestão, categoria e motivo; aceitar/
  rejeitar individual ou todas; nada muda sem o toque da fono.
- **Editor tipo documento**: página A4, fontes, tamanhos 10–24px, títulos,
  negrito/itálico/sublinhado, cor, alinhamento (incl. centralizar/justificar),
  listas, espaçamento entre linhas; PDF real preservando formatação, com
  marca "Rascunho — não finalizado" até finalizar.
- **Rascunhar a partir da ficha**: só dados reais do prontuário, fontes
  listadas, `[preencher: ...]` onde falta informação, conduta nunca inventada.
- **Ciclo com revisão obrigatória**: rascunho → revisado (atestado) →
  finalizado (só doctor, atestado, imutável; complemento só por adendo),
  histórico de versões e auditoria.

## 0.10.0-beta — Ficha sem duplicatas + P0 quick wins (2026-12-14)

### Corrigido (ficha do paciente)
- Fonte única de verdade: idade derivada de `birth_date` (não mais gravada),
  `has_responsible` derivado do objeto `responsible`, nota privada canônica
  criptografada (`patients.notes` em texto puro não é mais gravado nem
  retornado em lista/ficha; legado legível só pelo endpoint da nota privada),
  aliases legados (`diagnosis`/`gender`/`cpf`) dobrados nos campos canônicos,
  sem defaults fabricados de sexo/gênero, cada dado exibido uma vez na ficha.

### Adicionado
- **Permissões por papel no backend** (P0.9): flags agenda/clínico/financeiro
  da secretária aplicadas na API, paciente só no portal, campos clínicos
  redigidos sem flag clínica.
- **Conflitos e duplicados** (P0.10): 409 em dupla marcação (profissional/sala,
  inclusive recorrência tudo-ou-nada) e paciente duplicado por CPF/e-mail com
  confirmação explícita; edição de atividade/pacote/despesa/equipe.
- **Consentimentos** (P0.2): TCLE tele, LGPD, gravação, compartilhamento e
  responsável por menor — textos MINUTA versionados com hash, aceite com
  data/IP/UA, revogável. Revisar com advogado/DPO antes do uso real.
- **Plano terapêutico mensurável** (P0.6) com metas, linha de base, critério,
  prazo, critério de alta e reavaliação com alerta de atraso.
- **Anamnese por área** (P0.7): voz, linguagem, MO, disfagia, fluência e
  audiologia — perguntas originais, sem itens de protocolos licenciados.
- **Documentos CFFa 645** (P0.8): declaração, atestado, relatório, parecer e
  laudo a partir do prontuário; CID/CIF só com preenchimento + consentimento;
  assinatura é placeholder explícito (sem assinatura eletrônica ainda).
- **Recuperação de senha** (P0.5 parcial): token com hash, expiração e uso
  único; sem SMTP configurado o sistema avisa honestamente que não enviou.
- **Exportação** (P0.12): JSON por paciente/clínica, escopado e auditado;
  política de retenção de 20 anos documentada.
- Landing sem promessas falsas (P0.15) e `docs/INTEGRATIONS-TODO.md` com os
  passos de conta/credencial para WhatsApp, vídeo, NFS-e, assinatura e
  cobrança do SaaS — nada fingido.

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
