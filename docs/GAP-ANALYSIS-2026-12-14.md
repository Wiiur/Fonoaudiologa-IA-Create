# VoxIntelligence — Análise de Lacunas: o que falta para ser um sistema completo para fonoaudiólogos

**Data:** 14/12/2026 · **Versão analisada:** v0.9.0-beta (branch `hardening/launch-readiness`)
**Método:** inventário do código/PRD/auditoria + pesquisa de dores reais de fonoaudiólogos/clínicas no Brasil, concorrentes (generalistas e nichados), normas CFFa (777/2025 prontuário, 580/2020 telefonoaudiologia, 645/2021 documentos), LGPD, ANS/TISS, NFS-e/Receita Saúde e fronteira ANVISA SaMD. Fontes citadas ao longo do texto. **Não é aconselhamento jurídico nem clínico.**

---

## 1. A tese central

Fonoaudiologia não é "consulta médica avulsa": a unidade de trabalho é a **série de sessões recorrentes por meses**, muitas vezes infantil, com responsável legal, pacote/mensalidade ou convênio, evolução a cada sessão, relatório periódico para família/escola/médico/operadora e tarefa de casa entre sessões. Sistemas médicos genéricos (iClinic, Feegow, Amplimed, GestãoDS) modelam bem consulta/CID/prescrição e mal pacote de terapia, saldo de sessões, falta, devolutiva e exercício domiciliar. Nichados baratos (OiClinic R$29,90/mês, Terapeia, Terapee, Sodof, ByDoctor) falam a língua da terapia, mas profundidade de TISS/NFS-e/assinatura/escala é incerta.

**Espaço do VoxIntelligence:** unir rigor CFFa 777/580 + rotina de sessões/pacotes + métricas clínicas por área (voz já é o diferencial) + família/escola/casa — sem fingir que protocolo pago pode ser copiado nem que IA pode diagnosticar sem regularização.

## 2. O que já existe e é forte

- **Núcleo clínico real e conectado:** agenda recorrente (presencial/tele, salas, bloqueios), pacientes com responsável legal, SOAP, protocolos de voz (QVV, IDV-10, ESV, CAPE-V com escore), formulário público de protocolo com token, atividades domiciliares com adesão no portal, diários, anexos privados, relatórios com IA, PDF.
- **Voice Lab com Praat real** (F0, jitter, shimmer, HNR, formantes, CPP aprox.) + 12 desafios vocais guiados com métricas — nenhum generalista tem isso; é o diferencial defensável (com a ressalva de validação clínica abaixo).
- **Copiloto IA com contexto do paciente** e rascunho de mensagens/relatórios.
- **Financeiro particular funcional:** pacotes, Pix via Asaas (subconta, cobrança, webhook), despesas, saldo, recibo IRPF.
- **Base técnica pós-blindagem:** autenticação própria (Google OAuth PKCE + e-mail/senha bcrypt), isolamento por clínica testado, uploads privados, auditoria, beta fechado versionado.

## 3. O que falta — P0 (sem isso não é produto lançável/cobrável)

| # | Lacuna | Problema real que resolve | Esforço | Dependência |
|---|---|---|---|---|
| P0.1 | **Assinatura eletrônica avançada/qualificada** (CFFa 777/2025 art. 5º–6º) + adendo sem sobrescrever evolução finalizada | Prontuário eletrônico só é válido assinado; hoje SOAP não tem assinatura, edição nem adendo | M | Provedor de assinatura (Lei 14.063/2020); ICP-Brasil p/ qualificada |
| P0.2 | **Consentimentos completos:** TCLE de telefonoaudiologia (CFFa 580), LGPD dados sensíveis, gravação áudio/vídeo, compartilhamento escola/equipe, criança/responsável | Sem TCLE arquivado, teleatendimento é irregular; gravar voz de criança sem base é risco LGPD | M | Textos validados por advogado/DPO |
| P0.3 | **Notificações reais:** lembrete/confirmação WhatsApp (API oficial), e-mail, cancelamento/remarcação pelo paciente, lista de espera | Falta sem aviso é a dor nº 1; hoje toggles existem mas **nada é enviado**; landing promete lembrete IA que não existe | M | WhatsApp Business API (opt-in, templates Meta) |
| P0.4 | **Teleatendimento de verdade:** vídeo integrado ou link controlado, registro de plataforma/facilitador/intercorrência, checklist de adequação | Hoje é só flag `mode`; CFFa 580 exige TCLE, plataforma registrada, equivalência | M | WebRTC/provedor; consentimento de gravação |
| P0.5 | **Comercial do próprio SaaS:** cadastro self-service, planos, assinatura recorrente, trial, dunning, recuperação de senha | Hoje ninguém consegue assinar/pagar o Vox; beta é manual; sem reset de senha | M | Gateway (Asaas/Stripe); CDC 7 dias |
| P0.6 | **Plano terapêutico mensurável:** objetivos curto/longo prazo, linha de base, critério, prazo, critério de alta, reavaliação programada | Sem isso, evolução vira texto solto, relatório vira retrabalho e convênio nega continuidade | M | Desenho clínico por área |
| P0.7 | **Anamnese estruturada por área** com pré-preenchimento pelo responsável (link antes da 1ª sessão) | Anamnese longa consome a primeira sessão; hoje é formulário genérico | M | Conteúdo clínico próprio (não copiar protocolo) |
| P0.8 | **Documentos CFFa 645 separados:** declaração, atestado, laudo, parecer, relatório — com destinatário/finalidade, consentimento p/ CID/CIF no documento, entrega registrada | Escola/médico/convênio pedem documentos distintos; "relatório IA genérico" não atende | M | Templates jurídicos/clínicos |
| P0.9 | **Permissões reais no backend por papel** (secretária não vê prontuário por padrão; flags agenda/clínico/financeiro aplicadas na API) | Hoje flags são só frontend; secretária chama endpoints clínicos | S | — |
| P0.10 | **CRUD básico que falta:** editar paciente completo, editar/remarcar consulta com checagem de conflito, editar/excluir atividade/pacote/despesa, editar permissões da equipe | Erro de digitação hoje é incorrigível; conflito de agenda não é detectado | S–M | — |
| P0.11 | **Fiscal honesto e funcional:** NFS-e nacional via API (CNPJ, subitem 4.08), orientação Receita Saúde (PF), corrigir botão "Emitir NFSe Oficial" que só salva rascunho | Nota/recibo é dor semanal; promessa fiscal falsa é risco CDC | M | Emissor nacional/município; contador |
| P0.12 | **Exportação/portabilidade e retenção 20 anos:** exportar prontuário (PDF + estruturado), plano de saída, backup/restauração testados | CFFa 777: guarda permanente/20 anos; clínica não pode ficar refém do fornecedor | M | Contrato controlador/operador |
| P0.13 | **Validação clínica das métricas de voz** e correção dos cálculos sinalizados (normas MDVP em Praat, CPP≈CPPS, MPT contínuo, S/Z por tarefa, intensidade calibrada) | Número errado em laudo é risco clínico e de credibilidade | M | Fonoaudiólogo validador; estudo de referência |
| P0.14 | **Licença dos textos de protocolo** (QVV/IDV/CAPE-V e futuros) ou padrão "traga seu protocolo licenciado" com registro de escores | Validado ≠ livre para embutir em SaaS pago (Lei 9.610/1998; ABFW/Pró-Fono é o exemplo clássico) | S (processo) | Detentores (Pró-Fono, Vetor, autores) |
| P0.15 | **Corrigir promessas da landing** (lembrete WhatsApp IA, validade fiscal, DMED automático) até existirem | CDC: publicidade enganosa | S | — |

## 4. P1 — Diferenciadores (ganhar do nichado e do generalista)

| # | Item | Problema que resolve | Esforço | Dependência |
|---|---|---|---|---|
| P1.1 | **Protocolos por área como contêiner de escores + gráfico longitudinal** (linguagem infantil: PCC-R/processos; MO: AMIOFE/MBGR escores; disfagia: EAT-10/FOIS/IDDSI registrado; fluência: % sílabas gaguejadas; audiologia: audiograma) | Fono de outras áreas não se vê no produto hoje (voz-cêntrico) | L | Licenças; desenho clínico |
| P1.2 | **Audiologia completa:** audiograma gráfico (limiares por frequência/orelha), logoaudiometria, imitanciometria, laudo, triagem neonatal/reteste, AASI | Área inteira sem cobertura; Sodof já oferece | L | Equipamentos/importação; ANVISA se laudo automático |
| P1.3 | **TISS de verdade ou integração:** guias SP/SADT, autorização/saldo, lote XML validado, retorno, glosa/recurso, conciliação | Clínica com convênio vive de autorização e glosa; hoje XML local sem envio | L | Versão TISS vigente ANS; regras por operadora |
| P1.4 | **Relatório escola/médico/convênio gerado do prontuário** (objetivos, faltas, protocolos, gráficos) com revisão e assinatura | Devolutiva consome horas não remuneradas | M | P0.6 + P0.8 |
| P1.5 | **Casa que funciona:** tarefa curta com vídeo/áudio-modelo do próprio fono, lembrete no horário, registro feito/não feito, ajuste de dose | Adesão domiciliar é baixa; PDF não resolve (evidência mista, vídeo-modelo ajuda) | M | P0.3 notificações |
| P1.6 | **Evolução em <2 min:** ditado/transcrição IA revisável, dados de desempenho (tentativas/acertos, nível de ajuda), modelos por área | Evolução de cada sessão é o maior custo de tempo | M | IA documental (não diagnóstica) p/ ficar fora de SaMD |
| P1.7 | **Captação:** página pública por profissional/área com agendamento online, origem do lead, funil contato→avaliação→início, reativação com opt-in | Agenda vazia = clínica morta; indicação médica/escolar é o canal | M | Ética CFFa publicidade; LGPD marketing |
| P1.8 | **Multi-profissional de verdade:** repasse por sessão/produção, agenda por profissional/sala, supervisão/estagiário, grupo com registro em cada prontuário | Clínica com equipe não fecha o mês hoje | M | Regras trabalhistas/PJ |
| P1.9 | **Alertas clínicos/operacionais:** autorização vencendo, reavaliação devida, pacote acabando, abandono de tratamento, aniversário/retorno | Continuidade e receita vazam sem alerta | S–M | P0.3 |
| P1.10 | **Portal do paciente completo:** documentos/relatórios, pagamentos, mensagens com a clínica, consentimentos, desafios em casa | Portal hoje é treino+diário; família quer o resto | M | LGPD/compartilhamento |

## 5. P2 — Nice-to-have

App nativo (PWA bem feito basta antes), Google Calendar sync, espectrograma PNG/exportação DOCX (código morto hoje), F0 ao vivo, relatório comparativo de desafios, DMED automático, ICP-Brasil A1 embutido, API pública/integrações, multi-unidade/franquia, BI avançado, marketplace de materiais terapêuticos.

## 6. O que NÃO construir (agora)

- **IA que sugere diagnóstico, CID/CIF, conduta, frequência, exercício ou nível IDDSI** — é SaMD (RDC 657/2022; Classe II+), exige regularização ANVISA, validação clínica e vigilância pós-mercado. Manter IA documental: transcrever, formatar, rascunhar o que o fono decidiu.
- **Embutir itens/estímulos/normas de ABFW, MTL-BR, TVIP, ADL, CONFIAS, SSI-4, OASES** sem licença escrita.
- **Classificação automática de disfonia/gagueira/disfagia por áudio/vídeo** sem validação e ANVISA.
- **Treinar modelo com prontuário/voz de paciente** sem base legal e contrato — risco LGPD e de co-controladoria.
- **Prontuário médico genérico** (prescrição, CID médico, exame laboratorial) — dilui o posicionamento fono-nativo.
- **Gamificação infantil complexa** antes de adesão básica funcionar.

## 7. Roadmap sugerido

**Beta fechado (agora → deploy):** P0.9, P0.10, P0.15, deploy com envs, migração de clínicas, rotação de segredos, decisão histórico git, advogado/DPO, validação voz (P0.13) em paralelo.
**v1.0 cobrável:** P0.1–P0.8, P0.11–P0.12, P1.4, P1.6, P1.9. Critério: uma clínica particular (voz/linguagem) opera o mês inteiro sem planilha paralela.
**v1.5 expansão:** P1.1–P1.3, P1.5, P1.7–P1.8, P1.10. Critério: clínica multiprofissional com convênio fecha faturamento sem sistema paralelo.
**Depois:** P2 conforme demanda pagante; SaMD só com programa regulatório próprio.

## 8. Preço de referência (mercado, dez/2026)

Nichados fono/terapia: R$29,90–147/mês. Generalistas: ~R$89–249/profissional/mês. Landing atual do Vox: R$197/mês — **acima do nicho**; só se sustenta com Voice Lab validado + P0 completo, ou reposicionar plano de entrada.

## Fontes principais

- CFFa 777/2025 (prontuário): https://www.sijur.com.br/dou/2025/04/14/resolucao-cffa-777-conselho-federal-de-fonoaudiologia.html
- CFFa 580/2020 telefonoaudiologia e 645/2021 documentos: https://www.legisweb.com.br/legislacao/?id=425791
- ANVISA SaMD RDC 657/2022: https://www.impactoregulatorio.com.br/blog/software-medico-inteligencia-artificial-anvisa
- Concorrentes nichados: https://www.oiclinic.com.br/fonoaudiologia/ · https://www.terapee.com.br/ · https://sodof.com.br/ · https://bydoctor.com.br/especialidades/fonoaudiologo
- Generalistas: https://www.gestaods.com.br/blog/melhores-sistemas-para-clinicas-e-consultorios/
- TISS/glosas: https://conclinica.com.br/importancia-da-guia-tiss-como-preencher/
- NFS-e/Receita Saúde: https://www.ezclinic.com.br/blog/nfs-e-nacional-clinicas-simples
- Validação QVV/IDV/PPAV: https://www.scielo.br/j/pfono/a/9FbVLswbVwqHGsTw5Rxydmr/?lang=pt
- Direitos autorais protocolos: Lei 9.610/1998 https://www.planalto.gov.br/ccivil_03/leis/l9610.htm
