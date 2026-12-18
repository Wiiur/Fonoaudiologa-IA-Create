# Política de retenção, exportação e plano de saída — VoxIntelligence

**Data:** 14/12/2026 · **Status:** política operacional do produto (beta
fechado). **Não é aconselhamento jurídico** — validar com advogado/DPO antes
de cobrar ou processar pacientes reais (ver `docs/LEGAL-RISKS-BR-2026-12-14.md`).

## 1. Prazo de guarda do prontuário: 20 anos

- O prontuário fonoaudiológico deve ser guardado por **no mínimo 20 anos**
  contados do último registro, em linha com a Lei nº 13.787/2018 (prontuário
  eletrônico) e a Resolução CFFa nº 777/2025. Na prática: **não apagar**
  evoluções, documentos, protocolos, anexos ou áudios clínicos por rotina de
  limpeza, "arquivamento" ou cancelamento de assinatura.
- Encerrar o acesso de uma clínica ao sistema **não** autoriza excluir o
  prontuário. Antes de qualquer desligamento, a clínica recebe a exportação
  completa (seção 3) e assume a guarda; o fornecedor só elimina a cópia
  operacional após confirmação escrita da clínica e decorrido o prazo
  contratual — nunca antes de entregar a exportação.
- Pedidos de exclusão de dados pessoais (LGPD) sobre prontuário esbarram na
  obrigação legal de guarda: anonimizar/bloquear o uso operacional quando
  cabível, manter o registro guardado pelo prazo legal, e registrar a decisão
  com orientação do DPO. Dados **não clínicos** (ex.: contato de lead que
  nunca virou paciente) seguem a minimização normal da LGPD.

## 2. O que é guardado e onde

| Dado | Onde vive hoje | Retenção |
|---|---|---|
| Pacientes, evoluções SOAP, agenda, protocolos, relatórios, documentos CFFa, atividades, diários | MongoDB (coleções escopadas por `clinic_id`) | 20 anos do último registro |
| Anexos e áudios (Voice Lab/desafios) | Storage de arquivos (`backend/storage.py`), download só autenticado | 20 anos; metadados na exportação, binários via download autenticado |
| Financeiro (pacotes, cobranças, despesas, recibos) | MongoDB | Prazo fiscal aplicável (mín. 5 anos) e, quando ligado ao atendimento, acompanhar o prontuário |
| Logs de auditoria | MongoDB (`audit_logs`) | Acompanhar o prontuário (são a prova de acesso/entrega/exportação) |
| Sessões, tokens de recuperação de senha, convites | MongoDB, só hashes | Efêmeros: expiram/revogam; sem valor após o uso |
| Backups | Responsabilidade operacional do deploy (ver seção 4) | Rotação definida no deploy; backup também é cópia do prontuário |

## 3. Exportação / portabilidade (implementado)

Autenticado, restrito ao fonoaudiólogo titular, escopado por clínica e
**registrado em auditoria**:

- `GET /api/export/patients/{patient_id}` — prontuário de um paciente em JSON
  estruturado: cadastro, evoluções, agenda, atividades, protocolos,
  relatórios, documentos CFFa (com entregas), metadados de anexos, análises
  e desafios vocais, pacotes e cobranças.
- `GET /api/export/clinic` — a clínica inteira: todos os pacientes e as
  coleções acima, equipe/contas (sem segredos), financeiro, configurações e
  logs de auditoria.
- UI: página **Documentos & Exportação** (`/documents`).
- Nunca exportados: senhas/hashes, tokens, chaves de API, segredos bancários,
  notas privadas criptografadas, mensagens do copiloto e sessões. Anexos e
  áudios vão como **metadados** (nome/tipo/data); os binários são baixados
  pela rota autenticada de anexos — numa saída definitiva, baixar também os
  arquivos de cada paciente ou o diretório de storage da clínica.

## 4. Backup e restauração (responsabilidade do deploy)

Desde 2026-12-18 o código faz backup criptografado 2x/dia (06:00 e 18:00
BRT) para bucket offsite, com manifesto de integridade, retenção de 35 dias
+ mensais por 12 meses e restore verificado — ver `docs/BACKUP.md`.
Para valer em produção, o responsável pelo deploy (Willian) precisa:

1. Configurar os secrets do workflow (chave de backup guardada também no
   cofre de senhas, bucket privado, service account restrita).
2. Versionamento no bucket de storage de anexos/áudios.
3. **Teste de restauração** mensal (banco de teste + abrir um prontuário)
   — backup nunca testado não é backup.
4. Alerta de falha do workflow ligado: backup que falha em silêncio não
   protege ninguém. Vazamento de backup é incidente LGPD.

## 5. Plano de saída (exit plan) de uma clínica

1. Clínica solicita a saída (ou o contrato termina).
2. Titular exporta a clínica inteira (`/documents` → "Exportar clínica
   inteira") e baixa os binários de anexos/áudios.
3. Conferência: abrir o JSON, conferir contagens (`counts`) contra a tela de
   pacientes e testar alguns prontuários/PDFs de documentos.
4. Clínica confirma por escrito o recebimento e assume a guarda de 20 anos
   (em sistema próprio, outro fornecedor ou arquivo digital íntegro).
5. Só então o acesso é encerrado; a cópia operacional é eliminada no prazo
   contratual, mantidos apenas os registros que a lei exigir do fornecedor
   (ex.: fiscais), sem uso clínico/comercial.
6. Nenhuma etapa pode ser usada como trava comercial: a exportação está
   disponível a qualquer momento, sem taxa e sem depender de suporte.

## 6. Lacunas conhecidas (não fingir que estão resolvidas)

- Exportação em PDF do prontuário completo por paciente: hoje há o compilado
  SOAP em PDF e PDFs de documentos individuais; o pacote estruturado é JSON.
- Backup/restauração automatizados e testados: dependem do deploy (seção 4).
- Assinatura eletrônica dos documentos: espaço em branco para assinatura
  manual ou provedor externo (ver `docs/INTEGRATIONS-TODO.md`).
- Contrato controlador/operador, DPO e textos de consentimento: advogado/DPO.
