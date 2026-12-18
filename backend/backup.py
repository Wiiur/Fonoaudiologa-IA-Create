"""Backup criptografado do VoxIntelligence (banco + arquivos), 2x/dia.

Desenho (dado médico sensível — LGPD):
- Dump de TODAS as coleções do Mongo (BSON Extended JSON) + arquivos de
  storage local (áudios/anexos) num tar.gz, criptografado com AES-256-GCM.
  A chave é BACKUP_ENCRYPTION_KEY (base64 de 32 bytes), separada da
  ENCRYPTION_KEY do app e guardada FORA do banco/bucket (cofre de senhas).
  Sem chave válida o backup NÃO roda (fail-closed, nunca texto puro).
- Manifesto .json ao lado, sem dado de paciente: timestamp, contagem por
  coleção, nº de arquivos, SHA-256 do arquivo criptografado. Permite
  conferir integridade sem descriptografar.
- Destino: GCS (BACKUP_GCS_BUCKET, offsite) e/ou diretório local
  (BACKUP_DIR). Em produção exige GCS — backup só no mesmo servidor que
  pode morrer não é backup (libera com ALLOW_LOCAL_BACKUP=true, explícito).
- Retenção: tudo por BACKUP_RETENTION_DAYS (padrão 35 dias, 2x/dia = 70
  cópias) + o primeiro backup de cada mês por 12 meses.
- Restore verificado: descriptografa, confere SHA-256 e contagens antes de
  tocar em qualquer banco; restaura só para banco alvo confirmado
  explicitamente e recusa sobrescrever a origem sem --allow-same-db.
Agendamento: .github/workflows/backup.yml (06:00 e 18:00 America/Sao_Paulo).
Runbook: docs/BACKUP.md.
"""
import base64
import hashlib
import io
import json
import os
import tarfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from bson import json_util
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

MAGIC = b"VOXBK1\n"
DEFAULT_RETENTION_DAYS = 35
MONTHLY_KEEP_MONTHS = 12


def load_key(raw: str | None = None) -> bytes:
    raw = (raw if raw is not None else os.getenv("BACKUP_ENCRYPTION_KEY", "")).strip()
    if not raw:
        raise RuntimeError(
            "BACKUP_ENCRYPTION_KEY não configurada: recusando backup sem "
            "criptografia. Gere com: python -c \"import base64,os;"
            "print(base64.b64encode(os.urandom(32)).decode())\" e guarde no "
            "cofre de senhas + secrets do agendador (nunca no banco/bucket).")
    try:
        key = base64.b64decode(raw, validate=True)
    except Exception as exc:
        raise RuntimeError("BACKUP_ENCRYPTION_KEY não é base64 válido.") from exc
    if len(key) != 32:
        raise RuntimeError("BACKUP_ENCRYPTION_KEY deve ter 32 bytes (AES-256).")
    return key


def encrypt_payload(plaintext: bytes, key: bytes) -> bytes:
    nonce = os.urandom(12)
    return MAGIC + nonce + AESGCM(key).encrypt(nonce, plaintext, MAGIC)


def decrypt_payload(blob: bytes, key: bytes) -> bytes:
    if not blob.startswith(MAGIC):
        raise ValueError("Arquivo não é um backup VoxIntelligence (magic inválido).")
    nonce = blob[len(MAGIC):len(MAGIC) + 12]
    return AESGCM(key).decrypt(nonce, blob[len(MAGIC) + 12:], MAGIC)


def build_archive(db, files_dir: Path | None = None,
                  now: datetime | None = None) -> tuple[bytes, dict]:
    """Retorna (tar.gz em bytes, manifesto sem dado sensível)."""
    now = now or datetime.now(timezone.utc)
    collections, counts = {}, {}
    for name in sorted(db.list_collection_names()):
        docs = list(db[name].find({}))
        collections[name] = docs
        counts[name] = len(docs)
    payload = {"format": 1, "created_at": now.isoformat(),
               "database": db.name, "collections": collections}
    buf = io.BytesIO()
    file_count = 0
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        data = json_util.dumps(payload).encode()
        info = tarfile.TarInfo("database.json")
        info.size = len(data)
        tar.addfile(info, io.BytesIO(data))
        if files_dir and Path(files_dir).is_dir():
            for path in sorted(Path(files_dir).rglob("*")):
                if path.is_file():
                    tar.add(path, arcname=f"files/{path.relative_to(files_dir)}")
                    file_count += 1
    manifest = {"format": 1, "created_at": now.isoformat(),
                "database": db.name, "collection_counts": counts,
                "total_documents": sum(counts.values()),
                "file_count": file_count}
    return buf.getvalue(), manifest


def parse_archive(archive: bytes) -> tuple[dict, dict[str, bytes]]:
    """Desempacota e valida; retorna (payload do banco, {caminho: bytes})."""
    files = {}
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
        for member in tar.getmembers():
            if not member.isfile():
                continue
            name = member.name
            if name.startswith("/") or ".." in Path(name).parts:
                raise ValueError(f"Caminho inseguro no backup: {name}")
            files[name] = tar.extractfile(member).read()
    if "database.json" not in files:
        raise ValueError("Backup sem database.json.")
    payload = json_util.loads(files.pop("database.json").decode())
    return payload, files


def verify_blob(blob: bytes, manifest: dict, key: bytes) -> dict:
    """Confere hash + descriptografa + contagens. Não toca em banco nenhum."""
    digest = hashlib.sha256(blob).hexdigest()
    if manifest.get("sha256") and digest != manifest["sha256"]:
        raise ValueError("SHA-256 não confere: backup corrompido ou trocado.")
    payload, files = parse_archive(decrypt_payload(blob, key))
    counts = {n: len(d) for n, d in payload["collections"].items()}
    if counts != manifest.get("collection_counts"):
        raise ValueError(f"Contagens divergem do manifesto: {counts}")
    return {"database": payload.get("database"),
            "created_at": payload.get("created_at"),
            "collection_counts": counts, "file_count": len(files)}


def restore_blob(blob: bytes, manifest: dict, key: bytes, target_db,
                 files_dir: Path | None = None) -> dict:
    """Restaura para target_db (já confirmado pelo chamador)."""
    info = verify_blob(blob, manifest, key)
    payload, files = parse_archive(decrypt_payload(blob, key))
    for name, docs in payload["collections"].items():
        target_db[name].delete_many({})
        if docs:
            target_db[name].insert_many(docs)
    if files_dir:
        root = Path(files_dir).resolve()
        for name, data in files.items():
            rel = name.removeprefix("files/")
            dest = (root / rel).resolve()
            if root not in dest.parents and dest != root:
                raise ValueError(f"Caminho inseguro no restore: {name}")
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
    return info


def backup_name(now: datetime) -> str:
    return f"vox-backup-{now.strftime('%Y%m%dT%H%M%SZ')}.tar.gz.enc"


def expired_backups(names: list[str], now: datetime,
                    retention_days: int = DEFAULT_RETENTION_DAYS) -> list[str]:
    """Fora da retenção diária e não é o 1º do mês dos últimos 12 meses."""
    parsed = []
    for name in names:
        stamp = Path(name).name.removeprefix("vox-backup-").removesuffix(".tar.gz.enc")
        try:
            parsed.append((datetime.strptime(stamp, "%Y%m%dT%H%M%SZ")
                           .replace(tzinfo=timezone.utc), name))
        except ValueError:
            continue  # arquivo estranho: nunca apagar o que não reconhecemos
    monthly_keep = {}
    for dt, name in sorted(parsed):
        monthly_keep.setdefault((dt.year, dt.month), name)
    cutoff = now - timedelta(days=retention_days)
    monthly_cutoff = now - timedelta(days=30 * MONTHLY_KEEP_MONTHS)
    expired = []
    for dt, name in parsed:
        if dt >= cutoff:
            continue
        if dt >= monthly_cutoff and monthly_keep[(dt.year, dt.month)] == name:
            continue
        expired.append(name)
    return expired


class LocalDestination:
    def __init__(self, directory: str):
        self.dir = Path(directory)
        self.dir.mkdir(parents=True, exist_ok=True)

    def put(self, name: str, data: bytes):
        (self.dir / name).write_bytes(data)

    def list(self) -> list[str]:
        return [p.name for p in self.dir.glob("vox-backup-*.tar.gz.enc")]

    def delete(self, name: str):
        (self.dir / name).unlink(missing_ok=True)
        (self.dir / (name + ".manifest.json")).unlink(missing_ok=True)


class GCSDestination:
    def __init__(self, bucket: str, prefix: str = "backups/vox/"):
        from google.cloud import storage
        self.bucket = storage.Client().bucket(bucket)
        self.prefix = prefix

    def put(self, name: str, data: bytes):
        self.bucket.blob(self.prefix + name).upload_from_string(data)

    def list(self) -> list[str]:
        return [b.name.removeprefix(self.prefix)
                for b in self.bucket.list_blobs(prefix=self.prefix)
                if b.name.endswith(".tar.gz.enc")]

    def delete(self, name: str):
        self.bucket.blob(self.prefix + name).delete()
        try:
            self.bucket.blob(self.prefix + name + ".manifest.json").delete()
        except Exception:
            pass


def destinations_from_env() -> list:
    dests = []
    bucket = os.getenv("BACKUP_GCS_BUCKET", "").strip()
    local = os.getenv("BACKUP_DIR", "").strip()
    if bucket:
        dests.append(GCSDestination(bucket))
    if local:
        dests.append(LocalDestination(local))
    if not dests:
        raise RuntimeError("Nenhum destino de backup: defina BACKUP_GCS_BUCKET "
                           "(recomendado, offsite) e/ou BACKUP_DIR.")
    if (os.getenv("APP_ENV", "production").lower() == "production"
            and not bucket
            and os.getenv("ALLOW_LOCAL_BACKUP", "").lower() != "true"):
        raise RuntimeError(
            "Produção exige backup offsite (BACKUP_GCS_BUCKET). Backup só no "
            "servidor local morre junto com ele; para aceitar mesmo assim, "
            "defina ALLOW_LOCAL_BACKUP=true conscientemente.")
    return dests


def run_backup(db, destinations: list, key: bytes,
               files_dir: Path | None = None,
               retention_days: int = DEFAULT_RETENTION_DAYS,
               now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    archive, manifest = build_archive(db, files_dir=files_dir, now=now)
    blob = encrypt_payload(archive, key)
    manifest["sha256"] = hashlib.sha256(blob).hexdigest()
    manifest["size_bytes"] = len(blob)
    name = backup_name(now)
    # Verifica o que acabou de gerar ANTES de considerar sucesso.
    verify_blob(blob, manifest, key)
    for dest in destinations:
        dest.put(name, blob)
        dest.put(name + ".manifest.json",
                 json.dumps(manifest, indent=2).encode())
        for old in expired_backups(dest.list(), now, retention_days):
            dest.delete(old)
    manifest["name"] = name
    manifest["destinations"] = len(destinations)
    return manifest
