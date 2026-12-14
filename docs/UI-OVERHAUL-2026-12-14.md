# VoxIntelligence — UI Overhaul (AFTER) — 2026-12-14

Fase 3 (integração/fechamento) do overhaul iniciado na auditoria
`docs/UI-AUDIT-2026-12-14.md` (antes: v0.11.0-beta, commit `cfec127`).
Resultado: **v0.12.0-beta**. Nenhuma função clínica/legal foi removida;
rotas, permissões e chamadas de API foram preservadas. Sem push/deploy —
commits locais na branch `hardening/launch-readiness`.

Commits do overhaul:

| Fase | Commit | Escopo |
|---|---|---|
| 1 | `d9b895a` | Screenshots BEFORE (72) + auditoria |
| 2C | `3211254` | Análise Vocal, Desafios Vocais, Copiloto, Documentos da clínica, formulário de protocolo |
| 2A | `a597f29` | Fundação: tokens, primitivas, navegação agrupada + bottom nav mobile |
| 2D | `99970cc` | Dinheiro/admin/auth/portal (Faturamento, Configurações, landing, login, portal) |
| 2B | `c6677a5` | Núcleo clínico (Início, Agenda, Pacientes, ficha, editor de relatórios) |
| 3 | `4cb150f` | Varredura final: últimos roxo/índigo e emoji em comentários |
| 3 | (este) | Release 0.12.0-beta + screenshots AFTER (72) + este documento |

## Direção de design

**Uma identidade só: a do Portal do Paciente, promovida a sistema.**
A auditoria encontrou dois produtos visuais (clínica terracota/creme ×
portal verde-pinho). O overhaul aproximou a clínica do portal — que já era
a tela mais acessível (contraste 6,41:1, alvos grandes) — e não o contrário.

- **Tokens** (`frontend/tailwind.config.js`, `frontend/src/index.css`):
  `ink #173F35`, `pine #0E6B5C`, `pine-dark #0A5549`, `coral #C7512F`
  (um CTA primário por tela), `ochre #E9A13B` (foco/acento gráfico, nunca
  texto corrido), `mist #EEF3F0`, `sage #DCE8E1`, `line #D8E0DA`,
  `ink-soft #46524D`. Paletas legadas (stone/indigo/sky/blue/emerald/
  teal/green/rose/red/amber/gray/slate/zinc/neutral) remapeadas para
  escalas derivadas dos tokens, para nenhuma página não editada destoar.
- **Tipografia:** Atkinson Hyperlegible (corpo), Bricolage Grotesque
  (títulos), JetBrains Mono (horários/valores). Piso de texto de 12px
  (`text-xs`); `text-[10px]`/`text-[9px]` zerados. Hierarquia por peso
  real (semibold/medium) em vez de tudo `font-bold` + uppercase.
- **Superfícies:** raio 8/12/16, borda **ou** sombra (nunca os dois),
  cartões planos (`card-clinical`), tabelas densas onde o dado pede
  (equipe, pacientes), sem gradientes, sem glass/`backdrop-blur`, sem
  palco escuro "fintech" — superfícies escuras são `ink` sólido.
- **Iconografia/vocabulário:** `Sparkles`/`BrainCircuit`/`Bot` e emoji
  renderizado removidos (feedback virou ícone Lucide + texto). Nomes
  únicos por conceito (ver tabela de renomeações abaixo).
- **Acessibilidade:** contraste AA no texto (o terracota reprovava com
  3,39:1), alvos de toque ≥44px, `role=tablist/tab` + `aria-selected`
  nas barras de abas, `aria-label` em botões só-ícone, campos com
  `<label>` de verdade, foco visível ochre + borda pine,
  `prefers-reduced-motion` mantido, `custom-scrollbar` finalmente definida.
- **Navegação:** sidebar agrupada **Clínica** (Início, Agenda, Pacientes,
  Análise vocal, Desafios vocais, Copiloto) × **Gestão** (Financeiro,
  Documentos, Configurações), estado ativo com tick ochre; no mobile,
  topbar enxuta + **bottom nav** (Início/Agenda/Pacientes/Voz/Mais,
  filtrada por permissão) no lugar do hambúrguer — mesmo padrão do portal.
  Logo nova: TickMark (barras de onda).

## Página por página

| # | Tela | O que mudou |
|---|---|---|
| 01 | Landing `/` | Header sólido (sem glass), tokens pine/ink, selos legíveis em sentence case, **overflow mobile de 71px corrigido (medido: `scrollWidth=390=clientWidth`)**, selo "Beta Fechado · v0.12.0-beta" |
| 02 | Login | Mesmo sistema visual das outras telas de auth; campos rotulados; sem cabeçalho terracota |
| 03 | Esqueci a senha | Idem login |
| 04 | Onboarding (escolha de papel) | Cartões de papel nos tokens, contexto de marca |
| 05 | Portal join | Tokens do portal, estado honesto do convite |
| 06 | Setup colaborador | Fundo rosa removido; mesmo sistema de auth |
| 07 | Início (dashboard) | Saudação corrigida ("Boa noite, Helena."), 4 contadores + sessões de hoje uma única vez; **"Ações Rápidas" e "Inteligência de Negócio" removidas** (ver duplicações); atalhos Faturamento/Copiloto |
| 08 | Agenda | Grade semanal plana; **resumo/avisos duplicados e botões de integração mortos removidos**; nomes completos no mobile |
| 09 | Pacientes | Lista/cartões densos nos tokens, selos de status consistentes |
| 10 | Ficha — Visão Geral | Cabeçalho compacto: **1 ação primária (Análise vocal) + menu "…"** no lugar de 4 ações permanentes; no mobile o conteúdo da aba entra na primeira tela |
| 11 | Ficha — Protocolos e domínios | Renomeado de "Protocolos Inteligentes"; escores QVV/IDV-10/ESV/CAPE-V mantidos |
| 12 | Ficha — Análise Vocal (Lab) | Histórico nos tokens, link claro para a Análise Vocal |
| 13 | Ficha — Evoluções (SOAP) | Sem mudança funcional; hierarquia e contraste |
| 14 | Ficha — Plano, Anamnese e Consentimentos | Idem; consentimentos TCLE/LGPD/gravação intactos |
| 15 | Ficha — Atividades/Desafios | Emoji de feedback → ícone/texto |
| 16 | Ficha — **Faturamento & Pacotes** | Renomeado de "Financeiro & Pacotes" (um nome para o dinheiro) |
| 17 | Ficha — Exames/Anexos | Ícone de vídeo roxo → sky (fase 3) |
| 18 | Ficha — Relatórios | "Relatórios do paciente" esclarecido × "Documentos da clínica" |
| 19 | Editor de relatórios | Documento A4 mantido; chrome nos tokens; ciclo rascunho→revisado→finalizado intacto |
| 20 | Ficha — **Fiscal e resumo clínico** | Renomeado de "Inteligência & Fiscal" (recibo IRPF + resumo, sem prometer "inteligência") |
| 21 | Ficha — Notas Privadas | Sinalização de privacidade mantida, sem vermelho gritante |
| 22 | **Copiloto** | Nome único (era Científico/Fono IA/IA documental); disclaimer "não diagnostica" mantido e legível; contexto de paciente visível ("Consulta geral — sem paciente vinculado") |
| 23 | **Análise Vocal** | Formulário rotulado, estado vazio honesto com CTA de selecionar paciente, sem blur; explica a diferença para Desafios Vocais |
| 24 | **Desafios Vocais** | Palco escuro em gradiente → superfície clara/ink sólido; emoji → ícones; filtros segmentados mist/branco |
| 25 | **Faturamento** (`/packages`) | Título único; abas Visão geral/Mensalidades/Convênios e repasses/Fiscal e NFS-e/Conta; **tooltips "O que é esta tela?" removidos**; gráfico e cartões planos |
| 26 | Faturamento — Conta | "Psicobank (Conta)" → **Conta**; cartão bancário em gradiente → superfície plana |
| 27 | **Documentos da clínica** | Nome que distingue da Central de Relatórios da ficha; emissão CFFa/exportação intactas |
| 28 | Configurações (padrão) | **Abre em Equipe** (era Diários & Modelos); abas Equipe/Marca/Assinatura/Diários e modelos/Cofre/Histórico |
| 29 | Configurações — Equipe | Tabela densa de colaboradores/permissões (mesma tela do padrão — ver ressalvas) |
| 30 | Configurações — Marca | "Marca & Documentos" → Marca |
| 31 | Portal — Hoje | Identidade preservada (era a referência); treino do dia em ink sólido + CTA coral |
| 32 | Portal — Diário | Idem, alvos grandes mantidos |
| 33 | Portal — Termos | Consentimentos revogáveis mantidos |
| 34 | Portal — Perfil | Tamanho de texto ajustável mantido |
| 35 | Checkout sucesso | Botão volta para o nome que existe ("Faturamento", era "Gestão Financeira") |
| 36 | Formulário público de protocolo | Marca/tokens da clínica, escala legível; instrumento QVV intacto |

## Duplicações, remoções e fusões (com motivo)

Removido/rebaixado — nada clínico ou legal:

1. **Dashboard "Ações Rápidas"** — duplicava a sidebar a ~200px de distância.
2. **Dashboard "Inteligência de Negócio"** — % de pediatria/presencial/origem
   não muda a decisão diária de uma clínica solo; origem vivia "sem dados".
3. **Agenda: resumo + "Avisos do Sistema"** — repetiam os KPIs do Início;
   avisos eram texto estático.
4. **Agenda: botões de integração mortos** (Google sync "ainda não
   disponível") — escondidos até a integração existir.
5. **Ficha: 4 ações permanentes no cabeçalho** → 1 primária contextual +
   menu de overflow. No mobile o cabeçalho consumia a viewport inteira.
6. **Tooltips "O que é esta tela?"** (Faturamento) — se precisa explicar,
   renomeia/reorganiza; a tela foi renomeada e reorganizada.
7. **Gradientes/glass/emoji/ícones de IA** (`Sparkles`, `BrainCircuit`,
   `Bot`) — vocabulário visual genérico de template; substituídos por
   superfícies planas e ícones funcionais.
8. **Configurações abrindo em Diários & Modelos** → abre em **Equipe**
   (identidade/permissões primeiro, modelos depois).

Renomeações (um nome por conceito):

| Antes | Depois |
|---|---|
| Gestão & Faturamento / Gestão Financeira / Financeiro & Pacotes / Psicobank (Conta) | **Faturamento** (página) · **Faturamento & Pacotes** (aba da ficha) · **Conta** (aba) |
| Copiloto Científico / Copiloto Fono IA / Copiloto IA documental | **Copiloto** |
| Inteligência & Fiscal | **Fiscal e resumo clínico** |
| Protocolos Inteligentes e Domínios | **Protocolos e domínios** |
| Documentos & Exportação / Central de Relatórios | **Documentos da clínica** × **Relatórios** (do paciente) |
| Voice Lab / Análise Vocal (Lab) soltos | **Análise Vocal** (medir) × **Desafios Vocais** (treinar) |
| Equipe & Secretárias / Marca & Documentos / Diários & Modelos / Cofre & Recebimentos | **Equipe / Marca / Diários e modelos / Cofre** |

Mantido de propósito (não fundido): o dinheiro continua acessível pela
ficha (Faturamento & Pacotes, contexto do paciente) e pela página
Faturamento (visão da clínica), e o Cofre continua em Configurações —
são contextos de uso diferentes; o que saiu foi a ambiguidade de nomes.
A aba Fiscal e resumo clínico não foi dissolvida: recibo IRPF e resumo
seguem juntos na ficha, agora com nome honesto.

## Keep-list (preservado e verificado nos prints/smoke)

- Evoluções SOAP, plano terapêutico mensurável, anamnese por área,
  consentimentos TCLE/LGPD/gravação com minuta versionada e revogação
  (ficha 14 × portal 33, `ClinicalSections` reusado).
- Relatórios com ciclo rascunho → revisado → finalizado + adendo e editor
  documento (18/19); documentos CFFa 645 com gate CID/CIF (27);
  exportação JSON + auditoria (27, Configurações → Histórico); notas
  privadas separadas e sinalizadas (21); recibo IRPF com auditoria (20).
- Permissões por papel e isolamento por clínica (29); disclaimers de IA
  no Copiloto (22) e na landing (01); selo "Beta Fechado · v0.12.0-beta".
- Portal: bottom nav, alvos ≥56px, tamanho de texto, Termos revogáveis,
  diário e treinos (31–34).
- Protocolos QVV/IDV-10/ESV/CAPE-V com escores (11) e formulário público
  por token (36).

## Verificação (fase 3)

- **Varredura de resquícios** em `frontend/src`: `#D46F54`, classes
  purple/violet/indigo, `gradient` (só resta a palavra num comentário do
  `StatCard`), `backdrop-blur`, `text-[10px]`, `Sparkles`/`BrainCircuit`
  e emoji renderizado — **zero ocorrências**. Correções da fase 3:
  tom `info` do `Badge`/`StatCard` de indigo para a escala sky/info pelo
  nome; slider de Pitch do CAPE-V `accent-purple-500` → `accent-coral`;
  ícone de arquivo de vídeo `text-purple-500` → `text-sky-600`; emoji
  removido de 4 comentários em `PatientDetail.jsx`.
- **Build:** `REACT_APP_BACKEND_URL=http://localhost:8000 CI=true npx craco
  build` — compilado com sucesso, sem warnings (main 430,82 kB gzip,
  CSS 21,02 kB gzip).
- **Screenshots AFTER:** mesma receita do apêndice da auditoria (seed
  fictício em mongomock, sessões doctor/patient/unassigned, backend real
  :8000, build estático :3000, Playwright 1440×900 + 390×844, pt-BR,
  America/Sao_Paulo), mesmos 36 nomes em
  `docs/screenshots-ui-overhaul-2026-12-14/after/` — **72/72 ok, overflow
  horizontal 0px em todas as 72** (antes: landing mobile 71px). Textos de
  clique atualizados para os nomes novos (abas clicadas por
  `role=tab`: Faturamento & Pacotes, Fiscal e resumo clínico, Conta,
  Equipe, Marca; scroll para "Protocolos e domínios"). Inspeção visual
  das telas-chave (landing desktop/mobile, Início, agenda, ficha
  desktop/mobile, editor desktop/mobile, Análise Vocal, Desafios Vocais,
  Copiloto, Faturamento desktop/mobile, Configurações, portal mobile):
  sem quebra, sobreposição ou bottom nav cobrindo conteúdo — nenhuma
  correção adicional foi necessária nesta fase.
- **Smoke (Playwright):** landing mobile sem overflow
  (`scrollWidth=390`, `clientWidth=390`); login renderiza; Início
  renderiza; abas da ficha (Evoluções (SOAP), Faturamento & Pacotes,
  Fiscal e resumo clínico, Relatórios) alternam com `aria-selected=true`;
  editor de relatório abre; portal renderiza; zero `pageerror`.
- **Backend:** `pytest -q` — **103 passed, 50 skipped** (inalterado;
  overhaul é só frontend + versão).
- **Versão:** 0.12.0-beta em `VERSION`, `frontend/package.json`,
  `frontend/package-lock.json`, `backend/version.py` (fallback) e
  `frontend/src/constants/version.js` — `scripts/check_version_sync.py`
  OK; `/api/health` responde `0.12.0-beta`.

## Ressalvas conhecidas

- **Foto do hero da landing** é externa (Unsplash) e não carrega no
  ambiente offline dos prints — aparece só o `alt`, igual no BEFORE.
  Não é regressão do overhaul; trocar por asset local é recomendação
  futura (também elimina dependência externa em produção).
- **28 × 29 (Configurações):** como a aba padrão agora é Equipe, os
  prints 28 (padrão) e 29 (clique em Equipe) mostram a mesma tela —
  esperado, e é a prova visual da mudança de padrão.
- Estados vazios parciais do seed persistem (Copiloto sem conversa salva,
  Análise Vocal/Desafios sem paciente selecionado): é o estado real de
  entrada dessas telas.
- `font-bold` ainda aparece 288× em páginas/componentes (era 675× só nas
  páginas): títulos e ênfases legítimas; a hierarquia não depende mais
  só dele. Revisão fina de peso pode continuar oportunisticamente.
- Não fotografados (mesma cobertura do BEFORE): `/reset-password`,
  aba Treinos do portal separada, abas Assinaturas/Cofre/Histórico de
  Configurações e Mensalidades/Convênios/Fiscal do Faturamento além da
  Visão geral e da Conta.

## Antes × depois (36 telas)

Pares na mesma ordem/nome da auditoria. Caminhos relativos a este arquivo.

### 01-landing

| Antes (desktop) | Depois (desktop) | Antes (mobile) | Depois (mobile) |
|---|---|---|---|
| ![antes desktop](screenshots-ui-overhaul-2026-12-14/before/01-landing-desktop.png) | ![depois desktop](screenshots-ui-overhaul-2026-12-14/after/01-landing-desktop.png) | ![antes mobile](screenshots-ui-overhaul-2026-12-14/before/01-landing-mobile.png) | ![depois mobile](screenshots-ui-overhaul-2026-12-14/after/01-landing-mobile.png) |

### 02-login

| Antes (desktop) | Depois (desktop) | Antes (mobile) | Depois (mobile) |
|---|---|---|---|
| ![antes desktop](screenshots-ui-overhaul-2026-12-14/before/02-login-desktop.png) | ![depois desktop](screenshots-ui-overhaul-2026-12-14/after/02-login-desktop.png) | ![antes mobile](screenshots-ui-overhaul-2026-12-14/before/02-login-mobile.png) | ![depois mobile](screenshots-ui-overhaul-2026-12-14/after/02-login-mobile.png) |

### 03-forgot-password

| Antes (desktop) | Depois (desktop) | Antes (mobile) | Depois (mobile) |
|---|---|---|---|
| ![antes desktop](screenshots-ui-overhaul-2026-12-14/before/03-forgot-password-desktop.png) | ![depois desktop](screenshots-ui-overhaul-2026-12-14/after/03-forgot-password-desktop.png) | ![antes mobile](screenshots-ui-overhaul-2026-12-14/before/03-forgot-password-mobile.png) | ![depois mobile](screenshots-ui-overhaul-2026-12-14/after/03-forgot-password-mobile.png) |

### 04-onboarding

| Antes (desktop) | Depois (desktop) | Antes (mobile) | Depois (mobile) |
|---|---|---|---|
| ![antes desktop](screenshots-ui-overhaul-2026-12-14/before/04-onboarding-desktop.png) | ![depois desktop](screenshots-ui-overhaul-2026-12-14/after/04-onboarding-desktop.png) | ![antes mobile](screenshots-ui-overhaul-2026-12-14/before/04-onboarding-mobile.png) | ![depois mobile](screenshots-ui-overhaul-2026-12-14/after/04-onboarding-mobile.png) |

### 05-portal-join

| Antes (desktop) | Depois (desktop) | Antes (mobile) | Depois (mobile) |
|---|---|---|---|
| ![antes desktop](screenshots-ui-overhaul-2026-12-14/before/05-portal-join-desktop.png) | ![depois desktop](screenshots-ui-overhaul-2026-12-14/after/05-portal-join-desktop.png) | ![antes mobile](screenshots-ui-overhaul-2026-12-14/before/05-portal-join-mobile.png) | ![depois mobile](screenshots-ui-overhaul-2026-12-14/after/05-portal-join-mobile.png) |

### 06-setup-colaborador

| Antes (desktop) | Depois (desktop) | Antes (mobile) | Depois (mobile) |
|---|---|---|---|
| ![antes desktop](screenshots-ui-overhaul-2026-12-14/before/06-setup-colaborador-desktop.png) | ![depois desktop](screenshots-ui-overhaul-2026-12-14/after/06-setup-colaborador-desktop.png) | ![antes mobile](screenshots-ui-overhaul-2026-12-14/before/06-setup-colaborador-mobile.png) | ![depois mobile](screenshots-ui-overhaul-2026-12-14/after/06-setup-colaborador-mobile.png) |

### 07-dashboard

| Antes (desktop) | Depois (desktop) | Antes (mobile) | Depois (mobile) |
|---|---|---|---|
| ![antes desktop](screenshots-ui-overhaul-2026-12-14/before/07-dashboard-desktop.png) | ![depois desktop](screenshots-ui-overhaul-2026-12-14/after/07-dashboard-desktop.png) | ![antes mobile](screenshots-ui-overhaul-2026-12-14/before/07-dashboard-mobile.png) | ![depois mobile](screenshots-ui-overhaul-2026-12-14/after/07-dashboard-mobile.png) |

### 08-agenda

| Antes (desktop) | Depois (desktop) | Antes (mobile) | Depois (mobile) |
|---|---|---|---|
| ![antes desktop](screenshots-ui-overhaul-2026-12-14/before/08-agenda-desktop.png) | ![depois desktop](screenshots-ui-overhaul-2026-12-14/after/08-agenda-desktop.png) | ![antes mobile](screenshots-ui-overhaul-2026-12-14/before/08-agenda-mobile.png) | ![depois mobile](screenshots-ui-overhaul-2026-12-14/after/08-agenda-mobile.png) |

### 09-patients

| Antes (desktop) | Depois (desktop) | Antes (mobile) | Depois (mobile) |
|---|---|---|---|
| ![antes desktop](screenshots-ui-overhaul-2026-12-14/before/09-patients-desktop.png) | ![depois desktop](screenshots-ui-overhaul-2026-12-14/after/09-patients-desktop.png) | ![antes mobile](screenshots-ui-overhaul-2026-12-14/before/09-patients-mobile.png) | ![depois mobile](screenshots-ui-overhaul-2026-12-14/after/09-patients-mobile.png) |

### 10-patient-overview

| Antes (desktop) | Depois (desktop) | Antes (mobile) | Depois (mobile) |
|---|---|---|---|
| ![antes desktop](screenshots-ui-overhaul-2026-12-14/before/10-patient-overview-desktop.png) | ![depois desktop](screenshots-ui-overhaul-2026-12-14/after/10-patient-overview-desktop.png) | ![antes mobile](screenshots-ui-overhaul-2026-12-14/before/10-patient-overview-mobile.png) | ![depois mobile](screenshots-ui-overhaul-2026-12-14/after/10-patient-overview-mobile.png) |

### 11-patient-protocolos

| Antes (desktop) | Depois (desktop) | Antes (mobile) | Depois (mobile) |
|---|---|---|---|
| ![antes desktop](screenshots-ui-overhaul-2026-12-14/before/11-patient-protocolos-desktop.png) | ![depois desktop](screenshots-ui-overhaul-2026-12-14/after/11-patient-protocolos-desktop.png) | ![antes mobile](screenshots-ui-overhaul-2026-12-14/before/11-patient-protocolos-mobile.png) | ![depois mobile](screenshots-ui-overhaul-2026-12-14/after/11-patient-protocolos-mobile.png) |

### 12-patient-voicelab-tab

| Antes (desktop) | Depois (desktop) | Antes (mobile) | Depois (mobile) |
|---|---|---|---|
| ![antes desktop](screenshots-ui-overhaul-2026-12-14/before/12-patient-voicelab-tab-desktop.png) | ![depois desktop](screenshots-ui-overhaul-2026-12-14/after/12-patient-voicelab-tab-desktop.png) | ![antes mobile](screenshots-ui-overhaul-2026-12-14/before/12-patient-voicelab-tab-mobile.png) | ![depois mobile](screenshots-ui-overhaul-2026-12-14/after/12-patient-voicelab-tab-mobile.png) |

### 13-patient-soap

| Antes (desktop) | Depois (desktop) | Antes (mobile) | Depois (mobile) |
|---|---|---|---|
| ![antes desktop](screenshots-ui-overhaul-2026-12-14/before/13-patient-soap-desktop.png) | ![depois desktop](screenshots-ui-overhaul-2026-12-14/after/13-patient-soap-desktop.png) | ![antes mobile](screenshots-ui-overhaul-2026-12-14/before/13-patient-soap-mobile.png) | ![depois mobile](screenshots-ui-overhaul-2026-12-14/after/13-patient-soap-mobile.png) |

### 14-patient-clinical-consentimentos

| Antes (desktop) | Depois (desktop) | Antes (mobile) | Depois (mobile) |
|---|---|---|---|
| ![antes desktop](screenshots-ui-overhaul-2026-12-14/before/14-patient-clinical-consentimentos-desktop.png) | ![depois desktop](screenshots-ui-overhaul-2026-12-14/after/14-patient-clinical-consentimentos-desktop.png) | ![antes mobile](screenshots-ui-overhaul-2026-12-14/before/14-patient-clinical-consentimentos-mobile.png) | ![depois mobile](screenshots-ui-overhaul-2026-12-14/after/14-patient-clinical-consentimentos-mobile.png) |

### 15-patient-activities

| Antes (desktop) | Depois (desktop) | Antes (mobile) | Depois (mobile) |
|---|---|---|---|
| ![antes desktop](screenshots-ui-overhaul-2026-12-14/before/15-patient-activities-desktop.png) | ![depois desktop](screenshots-ui-overhaul-2026-12-14/after/15-patient-activities-desktop.png) | ![antes mobile](screenshots-ui-overhaul-2026-12-14/before/15-patient-activities-mobile.png) | ![depois mobile](screenshots-ui-overhaul-2026-12-14/after/15-patient-activities-mobile.png) |

### 16-patient-financial

| Antes (desktop) | Depois (desktop) | Antes (mobile) | Depois (mobile) |
|---|---|---|---|
| ![antes desktop](screenshots-ui-overhaul-2026-12-14/before/16-patient-financial-desktop.png) | ![depois desktop](screenshots-ui-overhaul-2026-12-14/after/16-patient-financial-desktop.png) | ![antes mobile](screenshots-ui-overhaul-2026-12-14/before/16-patient-financial-mobile.png) | ![depois mobile](screenshots-ui-overhaul-2026-12-14/after/16-patient-financial-mobile.png) |

### 17-patient-exams

| Antes (desktop) | Depois (desktop) | Antes (mobile) | Depois (mobile) |
|---|---|---|---|
| ![antes desktop](screenshots-ui-overhaul-2026-12-14/before/17-patient-exams-desktop.png) | ![depois desktop](screenshots-ui-overhaul-2026-12-14/after/17-patient-exams-desktop.png) | ![antes mobile](screenshots-ui-overhaul-2026-12-14/before/17-patient-exams-mobile.png) | ![depois mobile](screenshots-ui-overhaul-2026-12-14/after/17-patient-exams-mobile.png) |

### 18-patient-reports

| Antes (desktop) | Depois (desktop) | Antes (mobile) | Depois (mobile) |
|---|---|---|---|
| ![antes desktop](screenshots-ui-overhaul-2026-12-14/before/18-patient-reports-desktop.png) | ![depois desktop](screenshots-ui-overhaul-2026-12-14/after/18-patient-reports-desktop.png) | ![antes mobile](screenshots-ui-overhaul-2026-12-14/before/18-patient-reports-mobile.png) | ![depois mobile](screenshots-ui-overhaul-2026-12-14/after/18-patient-reports-mobile.png) |

### 19-patient-report-editor

| Antes (desktop) | Depois (desktop) | Antes (mobile) | Depois (mobile) |
|---|---|---|---|
| ![antes desktop](screenshots-ui-overhaul-2026-12-14/before/19-patient-report-editor-desktop.png) | ![depois desktop](screenshots-ui-overhaul-2026-12-14/after/19-patient-report-editor-desktop.png) | ![antes mobile](screenshots-ui-overhaul-2026-12-14/before/19-patient-report-editor-mobile.png) | ![depois mobile](screenshots-ui-overhaul-2026-12-14/after/19-patient-report-editor-mobile.png) |

### 20-patient-intelligence

| Antes (desktop) | Depois (desktop) | Antes (mobile) | Depois (mobile) |
|---|---|---|---|
| ![antes desktop](screenshots-ui-overhaul-2026-12-14/before/20-patient-intelligence-desktop.png) | ![depois desktop](screenshots-ui-overhaul-2026-12-14/after/20-patient-intelligence-desktop.png) | ![antes mobile](screenshots-ui-overhaul-2026-12-14/before/20-patient-intelligence-mobile.png) | ![depois mobile](screenshots-ui-overhaul-2026-12-14/after/20-patient-intelligence-mobile.png) |

### 21-patient-private-notes

| Antes (desktop) | Depois (desktop) | Antes (mobile) | Depois (mobile) |
|---|---|---|---|
| ![antes desktop](screenshots-ui-overhaul-2026-12-14/before/21-patient-private-notes-desktop.png) | ![depois desktop](screenshots-ui-overhaul-2026-12-14/after/21-patient-private-notes-desktop.png) | ![antes mobile](screenshots-ui-overhaul-2026-12-14/before/21-patient-private-notes-mobile.png) | ![depois mobile](screenshots-ui-overhaul-2026-12-14/after/21-patient-private-notes-mobile.png) |

### 22-copilot

| Antes (desktop) | Depois (desktop) | Antes (mobile) | Depois (mobile) |
|---|---|---|---|
| ![antes desktop](screenshots-ui-overhaul-2026-12-14/before/22-copilot-desktop.png) | ![depois desktop](screenshots-ui-overhaul-2026-12-14/after/22-copilot-desktop.png) | ![antes mobile](screenshots-ui-overhaul-2026-12-14/before/22-copilot-mobile.png) | ![depois mobile](screenshots-ui-overhaul-2026-12-14/after/22-copilot-mobile.png) |

### 23-voice-lab

| Antes (desktop) | Depois (desktop) | Antes (mobile) | Depois (mobile) |
|---|---|---|---|
| ![antes desktop](screenshots-ui-overhaul-2026-12-14/before/23-voice-lab-desktop.png) | ![depois desktop](screenshots-ui-overhaul-2026-12-14/after/23-voice-lab-desktop.png) | ![antes mobile](screenshots-ui-overhaul-2026-12-14/before/23-voice-lab-mobile.png) | ![depois mobile](screenshots-ui-overhaul-2026-12-14/after/23-voice-lab-mobile.png) |

### 24-voice-challenges

| Antes (desktop) | Depois (desktop) | Antes (mobile) | Depois (mobile) |
|---|---|---|---|
| ![antes desktop](screenshots-ui-overhaul-2026-12-14/before/24-voice-challenges-desktop.png) | ![depois desktop](screenshots-ui-overhaul-2026-12-14/after/24-voice-challenges-desktop.png) | ![antes mobile](screenshots-ui-overhaul-2026-12-14/before/24-voice-challenges-mobile.png) | ![depois mobile](screenshots-ui-overhaul-2026-12-14/after/24-voice-challenges-mobile.png) |

### 25-packages-financeiro

| Antes (desktop) | Depois (desktop) | Antes (mobile) | Depois (mobile) |
|---|---|---|---|
| ![antes desktop](screenshots-ui-overhaul-2026-12-14/before/25-packages-financeiro-desktop.png) | ![depois desktop](screenshots-ui-overhaul-2026-12-14/after/25-packages-financeiro-desktop.png) | ![antes mobile](screenshots-ui-overhaul-2026-12-14/before/25-packages-financeiro-mobile.png) | ![depois mobile](screenshots-ui-overhaul-2026-12-14/after/25-packages-financeiro-mobile.png) |

### 26-packages-bank

| Antes (desktop) | Depois (desktop) | Antes (mobile) | Depois (mobile) |
|---|---|---|---|
| ![antes desktop](screenshots-ui-overhaul-2026-12-14/before/26-packages-bank-desktop.png) | ![depois desktop](screenshots-ui-overhaul-2026-12-14/after/26-packages-bank-desktop.png) | ![antes mobile](screenshots-ui-overhaul-2026-12-14/before/26-packages-bank-mobile.png) | ![depois mobile](screenshots-ui-overhaul-2026-12-14/after/26-packages-bank-mobile.png) |

### 27-documents

| Antes (desktop) | Depois (desktop) | Antes (mobile) | Depois (mobile) |
|---|---|---|---|
| ![antes desktop](screenshots-ui-overhaul-2026-12-14/before/27-documents-desktop.png) | ![depois desktop](screenshots-ui-overhaul-2026-12-14/after/27-documents-desktop.png) | ![antes mobile](screenshots-ui-overhaul-2026-12-14/before/27-documents-mobile.png) | ![depois mobile](screenshots-ui-overhaul-2026-12-14/after/27-documents-mobile.png) |

### 28-settings

| Antes (desktop) | Depois (desktop) | Antes (mobile) | Depois (mobile) |
|---|---|---|---|
| ![antes desktop](screenshots-ui-overhaul-2026-12-14/before/28-settings-desktop.png) | ![depois desktop](screenshots-ui-overhaul-2026-12-14/after/28-settings-desktop.png) | ![antes mobile](screenshots-ui-overhaul-2026-12-14/before/28-settings-mobile.png) | ![depois mobile](screenshots-ui-overhaul-2026-12-14/after/28-settings-mobile.png) |

### 29-settings-equipe

| Antes (desktop) | Depois (desktop) | Antes (mobile) | Depois (mobile) |
|---|---|---|---|
| ![antes desktop](screenshots-ui-overhaul-2026-12-14/before/29-settings-equipe-desktop.png) | ![depois desktop](screenshots-ui-overhaul-2026-12-14/after/29-settings-equipe-desktop.png) | ![antes mobile](screenshots-ui-overhaul-2026-12-14/before/29-settings-equipe-mobile.png) | ![depois mobile](screenshots-ui-overhaul-2026-12-14/after/29-settings-equipe-mobile.png) |

### 30-settings-marca

| Antes (desktop) | Depois (desktop) | Antes (mobile) | Depois (mobile) |
|---|---|---|---|
| ![antes desktop](screenshots-ui-overhaul-2026-12-14/before/30-settings-marca-desktop.png) | ![depois desktop](screenshots-ui-overhaul-2026-12-14/after/30-settings-marca-desktop.png) | ![antes mobile](screenshots-ui-overhaul-2026-12-14/before/30-settings-marca-mobile.png) | ![depois mobile](screenshots-ui-overhaul-2026-12-14/after/30-settings-marca-mobile.png) |

### 31-portal

| Antes (desktop) | Depois (desktop) | Antes (mobile) | Depois (mobile) |
|---|---|---|---|
| ![antes desktop](screenshots-ui-overhaul-2026-12-14/before/31-portal-desktop.png) | ![depois desktop](screenshots-ui-overhaul-2026-12-14/after/31-portal-desktop.png) | ![antes mobile](screenshots-ui-overhaul-2026-12-14/before/31-portal-mobile.png) | ![depois mobile](screenshots-ui-overhaul-2026-12-14/after/31-portal-mobile.png) |

### 32-portal-diario

| Antes (desktop) | Depois (desktop) | Antes (mobile) | Depois (mobile) |
|---|---|---|---|
| ![antes desktop](screenshots-ui-overhaul-2026-12-14/before/32-portal-diario-desktop.png) | ![depois desktop](screenshots-ui-overhaul-2026-12-14/after/32-portal-diario-desktop.png) | ![antes mobile](screenshots-ui-overhaul-2026-12-14/before/32-portal-diario-mobile.png) | ![depois mobile](screenshots-ui-overhaul-2026-12-14/after/32-portal-diario-mobile.png) |

### 33-portal-consentimentos

| Antes (desktop) | Depois (desktop) | Antes (mobile) | Depois (mobile) |
|---|---|---|---|
| ![antes desktop](screenshots-ui-overhaul-2026-12-14/before/33-portal-consentimentos-desktop.png) | ![depois desktop](screenshots-ui-overhaul-2026-12-14/after/33-portal-consentimentos-desktop.png) | ![antes mobile](screenshots-ui-overhaul-2026-12-14/before/33-portal-consentimentos-mobile.png) | ![depois mobile](screenshots-ui-overhaul-2026-12-14/after/33-portal-consentimentos-mobile.png) |

### 34-portal-perfil

| Antes (desktop) | Depois (desktop) | Antes (mobile) | Depois (mobile) |
|---|---|---|---|
| ![antes desktop](screenshots-ui-overhaul-2026-12-14/before/34-portal-perfil-desktop.png) | ![depois desktop](screenshots-ui-overhaul-2026-12-14/after/34-portal-perfil-desktop.png) | ![antes mobile](screenshots-ui-overhaul-2026-12-14/before/34-portal-perfil-mobile.png) | ![depois mobile](screenshots-ui-overhaul-2026-12-14/after/34-portal-perfil-mobile.png) |

### 35-checkout-success

| Antes (desktop) | Depois (desktop) | Antes (mobile) | Depois (mobile) |
|---|---|---|---|
| ![antes desktop](screenshots-ui-overhaul-2026-12-14/before/35-checkout-success-desktop.png) | ![depois desktop](screenshots-ui-overhaul-2026-12-14/after/35-checkout-success-desktop.png) | ![antes mobile](screenshots-ui-overhaul-2026-12-14/before/35-checkout-success-mobile.png) | ![depois mobile](screenshots-ui-overhaul-2026-12-14/after/35-checkout-success-mobile.png) |

### 36-forms-protocolo

| Antes (desktop) | Depois (desktop) | Antes (mobile) | Depois (mobile) |
|---|---|---|---|
| ![antes desktop](screenshots-ui-overhaul-2026-12-14/before/36-forms-protocolo-desktop.png) | ![depois desktop](screenshots-ui-overhaul-2026-12-14/after/36-forms-protocolo-desktop.png) | ![antes mobile](screenshots-ui-overhaul-2026-12-14/before/36-forms-protocolo-mobile.png) | ![depois mobile](screenshots-ui-overhaul-2026-12-14/after/36-forms-protocolo-mobile.png) |
