#!/usr/bin/env python3
"""Backup, integrity checksum, and restore verification utility for AuditFlow AI."""

import argparse
import hashlib
import shutil
import sqlite3
import subprocess
import tempfile
from pathlib import Path


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_sqlite_backup_and_restore(db_path: Path, backup_dir: Path) -> dict:
    if not db_path.exists():
        raise FileNotFoundError(f"SQLite database not found: {db_path}")

    backup_dir.mkdir(parents=True, exist_ok=True)
    backup_file = backup_dir / f"{db_path.stem}.backup.db"

    src_conn = sqlite3.connect(str(db_path))
    dst_conn = sqlite3.connect(str(backup_file))
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()

    checksum = sha256_file(backup_file)
    with tempfile.TemporaryDirectory() as tmpdir:
        restored = Path(tmpdir) / "restored.db"
        shutil.copy2(backup_file, restored)
        assert sha256_file(restored) == checksum, "Restored copy checksum mismatch!"

        orig_conn = sqlite3.connect(str(db_path))
        rest_conn = sqlite3.connect(str(restored))
        try:
            tables = [
                r[0]
                for r in orig_conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
                ).fetchall()
            ]
            row_counts: dict[str, int] = {}
            for tbl in tables:
                orig_n = orig_conn.execute(f'SELECT COUNT(*) FROM "{tbl}"').fetchone()[0]
                rest_n = rest_conn.execute(f'SELECT COUNT(*) FROM "{tbl}"').fetchone()[0]
                if orig_n != rest_n:
                    raise RuntimeError(f"Restore row parity mismatch on {tbl}: {orig_n} != {rest_n}")
                row_counts[tbl] = orig_n
        finally:
            orig_conn.close()
            rest_conn.close()

    return {
        "dialect": "sqlite",
        "backup_file": str(backup_file),
        "sha256": checksum,
        "tables_verified": len(row_counts),
        "total_rows": sum(row_counts.values()),
    }


def verify_postgres_backup(database_url: str, backup_dir: Path) -> dict:
    backup_dir.mkdir(parents=True, exist_ok=True)
    dump_file = backup_dir / "auditflow_pg.dump"
    clean_url = database_url.replace("postgresql+psycopg://", "postgresql://")
    subprocess.run(["pg_dump", "--format=custom", f"--file={dump_file}", clean_url], check=True)
    checksum = sha256_file(dump_file)
    return {
        "dialect": "postgresql",
        "backup_file": str(dump_file),
        "sha256": checksum,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Verify database backup and restore integrity.")
    parser.add_argument("--sqlite-path", default="./auditflow_local.db")
    parser.add_argument("--backup-dir", default="./backups")
    parser.add_argument("--database-url", default="")
    args = parser.parse_args()

    if args.database_url.startswith("postgresql"):
        result = verify_postgres_backup(args.database_url, Path(args.backup_dir))
    else:
        result = verify_sqlite_backup_and_restore(Path(args.sqlite_path), Path(args.backup_dir))
    print(result)

