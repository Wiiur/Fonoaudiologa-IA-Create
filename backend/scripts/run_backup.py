"""CLI de backup/restore. Ver docs/BACKUP.md.

  python scripts/run_backup.py backup
  python scripts/run_backup.py verify <arquivo.enc> <manifesto.json>
  python scripts/run_backup.py restore <arquivo.enc> <manifesto.json> \
      --target-db vox_restore_test --confirm-target vox_restore_test
Restore nunca sobrescreve o banco de origem sem --allow-same-db.
"""
import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pymongo import MongoClient  # noqa: E402

import backup as bk  # noqa: E402


def _db(name=None):
    client = MongoClient(os.environ["MONGO_URL"])
    return client[name or os.getenv("DB_NAME", "fono_db")]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("backup")
    for cmd in ("verify", "restore"):
        p = sub.add_parser(cmd)
        p.add_argument("file")
        p.add_argument("manifest")
        if cmd == "restore":
            p.add_argument("--target-db", required=True)
            p.add_argument("--confirm-target", required=True)
            p.add_argument("--allow-same-db", action="store_true")
            p.add_argument("--files-dir", default=None)
    args = parser.parse_args(argv)
    key = bk.load_key()

    if args.cmd == "backup":
        files_dir = Path(os.getenv(
            "LOCAL_STORAGE_DIR",
            str(Path(__file__).resolve().parent.parent / "storage_data")))
        manifest = bk.run_backup(
            _db(), bk.destinations_from_env(), key,
            files_dir=files_dir if files_dir.is_dir() else None,
            retention_days=int(os.getenv("BACKUP_RETENTION_DAYS",
                                         bk.DEFAULT_RETENTION_DAYS)))
        print(json.dumps({k: manifest[k] for k in
                          ("name", "created_at", "total_documents",
                           "file_count", "size_bytes", "destinations")},
                         indent=2))
        return 0

    blob = Path(args.file).read_bytes()
    manifest = json.loads(Path(args.manifest).read_text())
    if args.cmd == "verify":
        print(json.dumps(bk.verify_blob(blob, manifest, key), indent=2))
        return 0

    source = os.getenv("DB_NAME", "fono_db")
    if args.confirm_target != args.target_db:
        raise SystemExit("Restore abortado: --confirm-target difere de --target-db.")
    if args.target_db == source and not args.allow_same_db:
        raise SystemExit(
            "Restore abortado: alvo é o banco de origem. Restaure primeiro "
            "para um banco de teste; só use --allow-same-db em desastre real, "
            "depois de conferir o verify.")
    info = bk.restore_blob(blob, manifest, key, _db(args.target_db),
                           files_dir=Path(args.files_dir) if args.files_dir else None)
    print(json.dumps({"restored_to": args.target_db, **info}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
