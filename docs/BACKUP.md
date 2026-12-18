# Backup VoxIntelligence — 2x por dia, criptografado, offsite

Pedido do Willian (2026-12-18): dado médico não pode se perder de jeito
nenhum. Escolha: **2 backups por dia** (06:00 e 18:00 America/Sao_Paulo),
criptografados, fora do servidor principal, com restauração testável.

## Como funciona

- `.github/workflows/backup.yml` roda 09:00 e 21:00 UTC (= 06:00/18:00 BRT)
  e também manualmente (workflow_dispatch).
- `backend/scripts/run_backup.py backup` despeja **todas** as coleções do
  Mongo + arquivos de storage local num tar.gz, criptografa com
  **AES-256-GCM** (`BACKUP_ENCRYPTION_KEY`, 32 bytes base64, separada da
  chave do app), verifica o arquivo gerado (hash + descriptografia +
  contagens) e só então envia para o bucket GCS `BACKUP_GCS_BUCKET`
  (prefixo `backups/vox/`), junto do manifesto `.manifest.json`
  (contagens + SHA-256, **sem** dado de paciente).
- Sem chave ou sem destino offsite em produção, o backup **falha alto**
  (nunca gera cópia em texto puro nem só no servidor local).
- Retenção: tudo por 35 dias (70 cópias) + 1º backup de cada mês por
  12 meses. Arquivo estranho no bucket nunca é apagado pela rotação.
- Áudios/anexos: se estiverem no GCS de storage, ative **versionamento**
  no bucket de storage; o backup inclui os arquivos locais quando existem.

## O que o Willian precisa configurar uma vez (secrets)

GitHub → repo → Settings → Secrets and variables → Actions:

| Secret | Valor |
|---|---|
| `MONGO_URL` | mesma connection string do Render |
| `DB_NAME` | nome do banco de produção |
| `BACKUP_ENCRYPTION_KEY` | gerar e guardar TAMBÉM no cofre de senhas (sem ela o backup é irrecuperável — de propósito) |
| `BACKUP_GCS_BUCKET` | bucket novo, só para backup, acesso privado |
| `GOOGLE_APPLICATION_CREDENTIALS_JSON` | service account com escrita **só** nesse bucket |

Gerar a chave (rodar local, nunca colar em chat):

```bash
python -c "import base64,os;print(base64.b64encode(os.urandom(32)).decode())"
```

Recomendado no bucket: versionamento ligado, regra de ciclo de vida como
segunda rede (expirar > 400 dias), e alerta de falha do workflow
(GitHub → Actions → notificações). Backup que falha em silêncio não existe.

## Verificar e restaurar (testar todo mês)

```bash
cd backend
# 1) Conferir integridade sem tocar em banco nenhum:
BACKUP_ENCRYPTION_KEY=... python scripts/run_backup.py verify \
  vox-backup-AAAAMMDDTHHMMSSZ.tar.gz.enc \
  vox-backup-AAAAMMDDTHHMMSSZ.tar.gz.enc.manifest.json

# 2) Restaurar para banco de TESTE e abrir o sistema apontando para ele:
MONGO_URL=... DB_NAME=fono_db BACKUP_ENCRYPTION_KEY=... \
python scripts/run_backup.py restore <arquivo.enc> <manifesto.json> \
  --target-db vox_restore_test --confirm-target vox_restore_test
```

Restore recusa sobrescrever o banco de origem; `--allow-same-db` só em
desastre real, depois do verify e de um backup novo do estado atual.

## Limites honestos

- RPO máximo: 12h (entre backups). Para RPO menor, snapshots contínuos do
  Atlas (PITR) como camada extra — o backup 2x/dia continua como cópia
  offsite criptografada independente do provedor do banco.
- A chave fora do cofre = backup inútil. Chave vazada + bucket vazado =
  dado médico exposto: por isso chave e bucket ficam separados.
- Este backup não substitui a guarda de prontuário de 20 anos
  (docs/RETENTION-POLICY.md); é a cópia operacional de recuperação.
