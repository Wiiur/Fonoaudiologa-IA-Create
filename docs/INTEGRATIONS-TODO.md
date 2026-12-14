# Integrações pendentes — costuras honestas e passos exatos

**Data:** 14/12/2026. Regra deste documento: **nada aqui está integrado**
salvo onde marcado "já existe". A landing e a UI devem dizer "em breve"
enquanto a integração correspondente não estiver em produção. Cada item
lista: estado atual no código (a costura), o que falta, e os passos exatos
de conta/credencial que só o Willian pode fazer (criar conta, pagar,
assinar termo, fornecer documento).

---

## 0. E-mail transacional (SMTP) — costura pronta, falta a conta

**Já existe:** recuperação de senha completa (`/auth/password-reset/*`,
token hasheado/expirável/uso único) com envio abstraído em
`backend/docs_routes.py::send_email`. Sem SMTP configurado, o sistema avisa
honestamente que nenhum e-mail foi enviado.

**Passos do Willian:**
1. Criar conta num provedor transacional (ex.: Resend, SendGrid, Amazon SES)
   ou usar SMTP do domínio próprio.
2. Verificar o domínio no provedor e publicar os registros DNS **SPF, DKIM
   e DMARC** que ele indicar (sem isso o e-mail cai em spam).
3. Gerar a credencial SMTP/API do provedor.
4. Definir no backend: `SMTP_HOST`, `SMTP_PORT=587`, `SMTP_USERNAME`,
   `SMTP_PASSWORD`, `SMTP_FROM=no-reply@<domínio>`, `SMTP_USE_TLS=true`
   (modelo em `backend/.env.example`) e `FRONTEND_URL` pública.
5. Testar: "Esqueci minha senha" no login → link chega → redefine → sessões
   antigas caem. Só depois anunciar a recuperação de senha como funcional.

---

## 1. WhatsApp Business API (lembretes/confirmação) — NÃO integrado

**Estado atual:** nenhum envio automático. Existem apenas: rascunho de
mensagem gerado por IA na ficha do paciente com botão manual `wa.me`
(`PatientDetail.jsx`), toggles de preferência no portal (não enviam nada) e
a agenda. A landing já diz "em breve".

**Falta construir:** cliente da WhatsApp Cloud API (Meta) ou BSP
(ex.: Twilio, Zenvia, 360dialog), templates aprovados, opt-in registrado,
webhook de status/resposta, fila de lembretes (24h/2h), confirmação/
cancelamento pelo paciente, custo por conversa no preço do plano.

**Passos do Willian:**
1. Criar/regularizar o **Meta Business Manager** da empresa e verificar o
   negócio (documentos da empresa; pode levar dias).
2. Criar um app no Meta for Developers com o produto **WhatsApp** e uma
   conta WhatsApp Business (WABA).
3. Registrar um **número de telefone dedicado** (não pode estar em uso no
   WhatsApp comum; migrar um número apaga o uso no app).
4. Gerar token permanente de System User e anotar `Phone Number ID` e
   `WABA ID` → entregar como envs (nomes sugeridos: `WHATSAPP_TOKEN`,
   `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_WABA_ID`, `WHATSAPP_VERIFY_TOKEN`).
5. Submeter os **templates** de lembrete/confirmação para aprovação da Meta
   (categoria utilidade; texto sem conteúdo clínico sensível).
6. Definir orçamento: conversas de utilidade são cobradas por conversa
   iniciada pela empresa — validar o custo no preço do plano antes de ligar.

**Não fazer:** automação via WhatsApp Web/não-oficial (risco de banimento do
número e de LGPD) como se fosse integração.

---

## 2. Teleatendimento com vídeo — NÃO integrado

**Estado atual:** a agenda só marca `mode: "telehealth"` ("Online"). Não há
vídeo, link controlado, registro de plataforma/facilitador/intercorrência
nem TCLE de telefonoaudiologia (CFFa 580/2020) — consentimentos são outro
workstream.

**Falta construir:** sala de vídeo por sessão (link único expirável),
registro no prontuário (plataforma, início/fim, facilitador, intercorrência),
checklist de adequação, consentimento de gravação separado (gravar só com
base legal; padrão: **não gravar**).

**Passos do Willian (escolher um caminho):**
- **Provedor gerenciado** (ex.: Daily.co, Twilio Video, LiveKit Cloud):
  criar conta, gerar API key, definir `VIDEO_PROVIDER_API_KEY` (e domínio da
  conta, se houver), conferir preço por minuto participante e onde os dados
  trafegam (LGPD/transferência internacional).
- **LiveKit/Jitsi self-hosted:** provisionar servidor, domínio com TLS e
  TURN; custo de operação e manutenção é seu.
- Em qualquer caminho: validar com advogado o TCLE de telefonoaudiologia e
  o registro exigido pela CFFa 580 antes de anunciar "teleatendimento".

---

## 3. NFS-e (nota fiscal de serviço) — NÃO integrado

**Estado atual:** `POST /api/finance/nfse/emit` apenas **salva um rascunho**
local; nada é enviado a prefeitura/Emissor Nacional. Atenção: o botão na UI
(`Packages.jsx`) ainda diz "Emitir NFSe Oficial" — **renomear para
"Salvar rascunho de NFS-e"** até a integração existir (risco CDC, P0.11).
TISS hoje é XML gerado localmente sem envio à operadora; DMED é CSV local —
nenhum dos dois é "automático" e a landing já reflete isso.

**Falta construir:** emissão via API do **Emissor Nacional da NFS-e**
(padrão nacional) ou provedor fiscal (ex.: Focus NFe, NFe.io, PlugNotas),
cancelamento, consulta de status, PDF/XML da nota, tratamento por município
e regime tributário; para PF, orientação de **Receita Saúde** (não é NFS-e).

**Passos do Willian:**
1. Confirmar com o **contador**: CNPJ da clínica, regime (Simples/MEI/PF),
   código de serviço (subitem 4.08 — fonoaudiologia), alíquota de ISS do
   município e se o município já aderiu ao Emissor Nacional.
2. Se for usar provedor fiscal: criar conta, contratar plano, cadastrar a
   empresa e o **certificado digital A1** (comprar de AC credenciada
   ICP-Brasil se ainda não tiver; guardar a senha fora do código).
3. Gerar a API key do provedor (ambiente de homologação primeiro) →
   envs sugeridas: `NFSE_PROVIDER_API_KEY`, `NFSE_ENV=homologacao`.
4. Homologar emitindo nota de teste, validar com o contador, só então
   trocar a UI para "Emitir NFS-e" e tirar o "em breve" da landing.

---

## 4. Assinatura eletrônica (prontuário e documentos) — NÃO integrado

**Estado atual:** documentos CFFa 645 saem com **espaço de assinatura em
branco** e aviso explícito de que não há assinatura eletrônica; evoluções
SOAP não são assinadas. Nada simula assinatura.

**Falta construir:** fluxo de assinatura avançada/qualificada (Lei
14.063/2020; CFFa 777/2025 arts. 5º–6º), trilha de evidências, carimbo de
tempo, adendo sem sobrescrever evolução finalizada (workstream clínico),
verificação pública do documento assinado.

**Passos do Willian (escolher um caminho):**
- **Provedor de assinatura** (ex.: Clicksign, ZapSign, D4Sign, Gov.br
  assinatura avançada quando aplicável): criar conta PJ, contratar plano,
  gerar API key/webhook secret → envs sugeridas:
  `ESIGN_PROVIDER_API_KEY`, `ESIGN_WEBHOOK_SECRET`.
- **Certificado ICP-Brasil** do profissional/clínica (A1 em nuvem ou A3):
  comprar de AC credenciada; definir como a chave é acessada sem sair do
  controle do titular (nunca subir `.pfx`+senha para o servidor sem HSM/
  cofre adequado).
- Validar com advogado qual nível (avançada × qualificada) o prontuário e
  cada documento exigem antes de anunciar "assinatura eletrônica".

---

## 5. Cobrança da assinatura do próprio SaaS — NÃO integrado

**Estado atual:** beta fechado manual; ninguém assina/paga o Vox pela
landing (botões dizem isso). O Asaas existente é para a clínica cobrar
**pacientes** (Pix), não para o Vox cobrar clínicas. Recuperação de senha
já existe (item 0); cadastro self-service, planos, trial e dunning, não.

**Falta construir:** cadastro self-service com verificação de e-mail,
planos/trial, assinatura recorrente, dunning (retentativa/aviso/suspensão
sem apagar prontuário — ver `docs/RETENTION-POLICY.md`), cancelamento e
reembolso (CDC: 7 dias em compra online), nota fiscal da mensalidade
(item 3), termos de uso/contrato controlador-operador.

**Passos do Willian:**
1. Definir planos/preços finais (referência de mercado no gap analysis:
   nicho R$ 29,90–147/mês; landing mostra R$ 197 como valor previsto).
2. Criar a conta de cobrança **da empresa do Vox** (Asaas ou Stripe —
   conta separada das subcontas das clínicas), completar KYC com documentos
   da empresa e conta bancária de recebimento.
3. Gerar API key + token de webhook → envs sugeridas:
   `SAAS_BILLING_API_KEY`, `SAAS_BILLING_WEBHOOK_TOKEN` (não reutilizar
   `ASAAS_API_KEY` das clínicas sem separar os fluxos).
4. Contratar advogado/DPO para termos, contrato e política de privacidade
   antes de abrir cadastro público.
5. Só então trocar a landing de "beta fechado" para assinatura aberta.

---

## Resumo de envs futuras (não definir valores fictícios em produção)

| Env | Integração | Quem fornece |
|---|---|---|
| `SMTP_HOST/PORT/USERNAME/PASSWORD/FROM` | E-mail/reset de senha | Provedor de e-mail (item 0) |
| `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_WABA_ID`, `WHATSAPP_VERIFY_TOKEN` | WhatsApp Cloud API | Meta Business (item 1) |
| `VIDEO_PROVIDER_API_KEY` | Vídeo de teleatendimento | Provedor de vídeo (item 2) |
| `NFSE_PROVIDER_API_KEY`, `NFSE_ENV` | NFS-e | Provedor fiscal + contador (item 3) |
| `ESIGN_PROVIDER_API_KEY`, `ESIGN_WEBHOOK_SECRET` | Assinatura eletrônica | Provedor de assinatura (item 4) |
| `SAAS_BILLING_API_KEY`, `SAAS_BILLING_WEBHOOK_TOKEN` | Assinatura do Vox | Asaas/Stripe da empresa (item 5) |
