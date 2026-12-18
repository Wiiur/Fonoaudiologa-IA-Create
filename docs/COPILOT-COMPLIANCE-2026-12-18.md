# Copiloto IA — auditoria de conformidade (2026-12-18)

> **Não é parecer jurídico.** Auditoria técnica de código contra LGPD
> (Lei 13.709/2018), CFFa (Código de Ética Res. 640/2021; prontuário
> Res. 777/2025; telefonoaudiologia Res. 580/2020), CFM Res. 2.454/2026
> (IA na medicina, em vigor 26/08/2026 — só quando há médico) e ANVISA
> RDC 657/2022 (SaMD). Veredito exige advogado/DPO + decisão regulatória.
> Complementa `docs/LEGAL-RISKS-BR-2026-12-14.md`.

## Veredito: NÃO estava conforme — corrigido e aprovado por Willian 2026-12-18, deploy v0.12.2-beta

### Achados graves (antes)
1. **Voice Lab “laudo IA” pedia diagnóstico + conduta**: `build_clinical_prompt`
   mandava gerar “Hipótese Diagnóstica Fonoaudiológica” (fenda/nódulo…),
   “Direcionamento Terapêutico” com técnicas, referências “obrigatórias”
   (risco de citação inventada) e incluía **nome, idade, sexo, queixa e
   notas** do paciente no prompt enviado ao Gemini. Isso é sugestão
   diagnóstica/terapêutica = risco SaMD (RDC 657/2022 exclui só
   administrativo/financeiro e dados sem finalidade clínica) e delegação
   indevida do ato profissional (CFFa; CFM 2.454/2026 se médico).
2. **Copiloto com guardrail fraco**: system prompt só vedava “diagnósticos
   estruturais definitivos”; UI dizia “sugere hipóteses”, oferecia botão
   “sugira um plano terapêutico de 4 semanas” e placeholder “descreva o
   quadro clínico, peça exercícios”.
3. **LGPD — saída externa sem trava**: mensagem + histórico crus (sem
   `anonymize_text`) iam para Gemini e, em fallback silencioso, OpenRouter/
   Llama — subprocessadores/transferência internacional sem gate de
   DPA/base legal no código; contexto “anonimizado” levava idade exata.
   Analytics enviava SOAP (anonimização só CPF/tel/e-mail/nome) pedindo
   avaliação de progresso. Dado de saúde/voz é sensível (art. 5º, II;
   bases do art. 11; tutela da saúde art. 11, II, f não cobre finalidade
   própria do fornecedor; art. 20 exige revisão humana de decisão
   automatizada — aqui o profissional decide, a IA não pode decidir).
4. **Transparência/exclusão enganosa**: “excluir conversa” apagava só o
   navegador; servidor mantinha `copilot_messages` sem prazo definido;
   localStorage guardava nome do paciente + trecho da mensagem.

### Correções aplicadas (v0.12.2-beta)
- `backend/copilot_guardrails.py`: escopo documental/educacional;
  recusa determinística pré-chamada de diagnóstico/hipótese/CID/CIF/
  prognóstico/triagem/conduta/plano/exercício/frequência/alta/prescrição/
  jailbreak; aviso de urgência; proibição de referências inventadas;
  faixa etária (minimização).
- **Fail-closed LGPD**: nenhuma chamada externa (Copiloto, analytics,
  laudo Voice Lab) sem `COPILOT_EXTERNAL_AI_ENABLED=true`, que o operador
  só deve definir após DPA/subprocessadores, mecanismo de transferência
  internacional (arts. 33–36), base legal do art. 11, RIPD e aviso ao
  paciente/profissional validados. Sem isso, respostas honestas locais.
- Prompt Voice Lab reescrito: descritivo, sem identificadores/queixa/notas,
  sem hipótese/conduta; fallback local sem “hipótese funcional”.
- Saída do Copiloto anonimizada (nome/CPF/tel/e-mail) quando habilitada;
  analytics só resumo documental descritivo, com system prompt.
- UI: disclaimer correto, sugestões documentais, aviso “não digite
  identificadores”, exclusão rotulada como só-local, localStorage sem
  nome/trecho clínico.
- Testes: `backend/tests/test_copilot_compliance.py`.

### O que código NÃO resolve (bloqueios antes de paciente real/cobrar)
- [ ] Advogado + encarregado/DPO; mapa controlador/operador, ROPA, RIPD.
- [ ] DPA + lista de subprocessadores (Google/OpenRouter ou substituto),
      no-train/retenção do provedor, SCC/transferência internacional,
      base legal por fluxo; consentimento específico quando exigido;
      informação ao paciente sobre uso de IA (e recusa, se CFM aplicável).
- [ ] Parecer ANVISA de intended-use: Copiloto documental + medidas
      acústicas descritivas fora de SaMD? Qualquer retorno a hipótese/
      conduta/interpretação individual reabre regularização.
- [ ] Retenção/exclusão real de `copilot_messages` (prazo, exportação,
      direitos do titular) e registro do uso de IA no prontuário quando
      o rascunho for aproveitado (profissional revisa/assina; CFFa 777).
- [ ] Validação clínica/bias, monitoramento de modelo/versão, pentest.

**Regra de produto:** se um dia quiserem hipótese/conduta por IA, isso é
outro produto regulatório (SaMD + validação + governança CFM/CFFa), não
uma mudança de prompt.

## Cadeia de IAs gratuitas (fallback blindado, 2026-12-18)
Ordem padrão: Gemini (chave free tier) -> OpenRouter modelo `:free` ->
Groq (free tier) -> Cerebras (free tier). Config: `COPILOT_AI_PROVIDERS`
(ordem), chaves `GEMINI_API_KEY`/`OPENROUTER_API_KEY`/`GROQ_API_KEY`/
`CEREBRAS_API_KEY`, modelos opcionais `*_MODEL`. Travas: sem
`COPILOT_EXTERNAL_AI_ENABLED=true` E provedor em
`COPILOT_APPROVED_PROVIDERS` (validado DPA/transferência por provedor),
nenhum é chamado — fallback nunca vai para subprocessador não aprovado.
OpenRouter sem sufixo `:free` é ignorado (sem cobrança surpresa).
Resposta coletada inteira e conferida (`check_output`) antes de exibir;
fora do escopo = descartada, tenta o próximo. Todos falhando = fallback
local determinístico. Ativar um provedor = validar juridicamente aquele
provedor, pôr a chave no Render e adicioná-lo a COPILOT_APPROVED_PROVIDERS.
