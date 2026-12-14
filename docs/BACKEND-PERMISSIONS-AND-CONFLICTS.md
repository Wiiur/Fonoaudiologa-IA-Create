# Backend — permissões por papel, conflitos de agenda e duplicidade (P0.9/P0.10)

Implementado em 2026-12-14 (branch `ws/backend`). As flags que antes só
existiam no frontend agora são aplicadas na API (`backend/core.py`:
`has_permission` / `require_permission` / `require_any_permission` /
`require_doctor`). O isolamento entre clínicas (`tenant_filter`) continua
valendo por cima: permissão nunca cruza tenant.

## Modelo de permissão

| Papel | Acesso |
|---|---|
| `doctor` (titular) | Total na própria clínica. |
| `secretary` | Só as flags concedidas em `permissions` (`agenda`, `clinical`, `financial`). Flag ausente/falsa = **sem acesso** (default-deny). Em especial, **não acessa prontuário por padrão**. `isOwner=true` equivale ao titular (como já fazia a UI). |
| `patient` | Só `/portal/*` (dados do próprio vínculo) e `/patients/link` (convite). Nenhum endpoint da clínica. |
| `unassigned` | Só onboarding (`/auth/me`, `/auth/role`, `/auth/profile`). |

Sem permissão → **403** com mensagem indicando a flag necessária.

### Endpoints por flag

- **agenda**: `GET/POST /patients`*, `PATCH /patients/{id}`,
  `POST /patients/{id}/invite`, `GET/POST/PATCH/DELETE /appointments`.
  (*`GET /patients` e `GET /patients/{id}` também aceitam `financial`,
  para faturamento.) Campos clínicos do cadastro (`chief_complaint`,
  `otorrhoea_diagnosis`, `notes`) são **omitidos das respostas** e
  ignorados na escrita para quem não tem `clinical`.
- **clinical**: `GET /records` (SOAP), protocolos, relatórios clínicos,
  atividades, pastas, anexos (incl. download), Voice Lab e desafios
  vocais, diários do paciente, templates de diário, copiloto IA,
  compilado de evolução.
- **financial**: pacotes, financeiro do paciente, despesas, saldo,
  dashboard financeiro, cobrança Pix/sync, convênios/TISS, NFSe, DMED,
  repasse, recibo IRPF, extrato bancário, leitura (mascarada) do cofre.
- **só titular** (mesmo com todas as flags): criar evolução SOAP,
  nota privada, equipe (`/team`), configurações, logs de auditoria,
  excluir paciente, escrever no cofre bancário, cartão da assinatura,
  saque.
- **dashboard** (`/dashboard/stats`): equipe vê o painel; sem `agenda`
  a lista do dia vem vazia, sem `clinical` a contagem de evoluções é 0.
- Públicos/token (inalterados): login, OAuth Google, formulário público
  de protocolo, setup de equipe por convite, webhook Asaas, admin.

Editar permissões: `PATCH /team/{member_id}` (titular), com merge flag a
flag; vale na requisição seguinte da secretária (a sessão relê a equipe).

## Conflito de agenda (double-booking)

`POST /appointments` e `PATCH /appointments/{id}` (remarcação) checam
sobreposição de horário **dentro da clínica** com agendamento não
cancelado (`cancelled`/`no_show` liberam o horário) e:

- mesmo **profissional** (`professional_id`; vazio = titular; legados sem
  o campo pertencem ao titular), ou
- mesma **sala física** (`room`; teleatendimento não ocupa sala, mas
  ocupa o profissional).

Intervalos encostados (fim == início) não conflitam. Recorrência valida
todas as ocorrências antes de gravar qualquer uma.

Conflito → **409**:

```json
{"detail": {"code": "appointment_conflict",
            "message": "Conflito de agenda: o profissional já tem atendimento neste horário (Ana, ...). Escolha outro horário, sala ou profissional.",
            "conflicts": [{"appointment_id": "...", "patient_name": "Ana",
                           "start": "...", "end": "...", "room": "sala_1",
                           "professional_id": "...",
                           "reason": "professional|room|both"}]}}
```

Horário inválido (fim ≤ início, data ilegível) → **400**.

## Paciente duplicado

`POST /patients` e `PATCH /patients/{id}` (ao trocar CPF/e-mail) comparam
**dentro da clínica**: CPF do paciente ou do responsável (só dígitos,
formatado ou não) e e-mail (case-insensitive).

Duplicidade → **409**:

```json
{"detail": {"code": "duplicate_patient",
            "message": "Já existe paciente nesta clínica com o mesmo CPF ou e-mail: Ana. ...",
            "matches": [{"patient_id": "...", "name": "Ana",
                         "matched_on": ["cpf"]}],
            "hint": "Para cadastrar mesmo assim, reenvie com allow_duplicate=true."}}
```

Reenviar com `allow_duplicate=true` (campo do payload ou query param no
POST; campo do payload no PATCH) cadastra mesmo assim — ex.: irmãos com o
e-mail do responsável — e a resposta traz `duplicate_warning` com os
matches. Mesmo CPF/e-mail em **outra clínica** não bloqueia.

## CRUD completado (P0.10)

- `PATCH/DELETE /activities/{id}` (clinical)
- `PATCH/DELETE /packages/{id}` (financial; excluir pacote **pago** → 409)
- `GET/PATCH/DELETE /finance/expenses[/{id}]` (financial; despesa nova é
  carimbada com o tenant da clínica)
- `PATCH /team/{id}` (titular; dados + permissões)
- `PATCH /patients/{id}` e `PATCH /appointments/{id}` endurecidos:
  allowlist de campos, validação de status/modo/horário, 404 real.

Fora deste escopo (outras frentes): edição/adendo de evolução SOAP
(assinatura — P0.1), exclusão de pastas/anexos em lote, UI de
confirmação de duplicidade/conflito no frontend (a API já devolve o
contrato acima).
