"""Backup and recovery utility for NexusAI persistent state.

Supports consistent SQLite online snapshots, knowledge graph JSON backups,
uploaded document storage archives, and evaluation experiment exports with
SHA-256 integrity verification on restore.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sqlite3
import tarfile
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


def _sha256_file(path: Path) -> str:
    hasher = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def _export_experiments_json(db_path: Path, export_path: Path) -> bool:
    """Export experiment_runs table rows to JSON when present."""
    if not db_path.exists():
        return False
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        tables = {
            row["name"]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
        if "experiment_runs" not in tables:
            return False
        rows = [dict(row) for row in conn.execute("SELECT * FROM experiment_runs").fetchall()]
        export_path.write_text(json.dumps(rows, indent=2, default=str), encoding="utf-8")
        return True
    finally:
        conn.close()


def create_backup(
    backup_dir: Path,
    db_path: Optional[Path] = None,
    graph_path: Optional[Path] = None,
    uploads_dir: Optional[Path] = None,
) -> Path:
    """Create a checksummed tar.gz backup of NexusAI database, graph, uploads, and experiments."""
    backup_dir = Path(backup_dir)
    backup_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    archive_path = backup_dir / f"nexusai_backup_{timestamp}.tar.gz"

    with tempfile.TemporaryDirectory() as tmp:
        staging = Path(tmp) / "payload"
        staging.mkdir(parents=True, exist_ok=True)
        files_manifest: List[Dict[str, Any]] = []

        if db_path and Path(db_path).exists():
            src_conn = sqlite3.connect(str(db_path))
            dst_db = staging / "nexusai.db"
            dst_conn = sqlite3.connect(str(dst_db))
            try:
                src_conn.backup(dst_conn)
            finally:
                dst_conn.close()
                src_conn.close()
            files_manifest.append(
                {
                    "relative_path": "nexusai.db",
                    "size_bytes": dst_db.stat().st_size,
                    "sha256": _sha256_file(dst_db),
                }
            )
            exp_export = staging / "experiments_export.json"
            if _export_experiments_json(dst_db, exp_export):
                files_manifest.append(
                    {
                        "relative_path": "experiments_export.json",
                        "size_bytes": exp_export.stat().st_size,
                        "sha256": _sha256_file(exp_export),
                    }
                )

        if graph_path and Path(graph_path).exists():
            dst_graph = staging / "knowledge_graph.json"
            shutil.copy2(graph_path, dst_graph)
            files_manifest.append(
                {
                    "relative_path": "knowledge_graph.json",
                    "size_bytes": dst_graph.stat().st_size,
                    "sha256": _sha256_file(dst_graph),
                }
            )

        if uploads_dir and Path(uploads_dir).exists():
            dst_uploads = staging / "uploads"
            dst_uploads.mkdir(parents=True, exist_ok=True)
            for item in sorted(Path(uploads_dir).rglob("*")):
                if item.is_file():
                    rel = item.relative_to(uploads_dir)
                    target = dst_uploads / rel
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(item, target)
                    rel_str = f"uploads/{rel.as_posix()}"
                    files_manifest.append(
                        {
                            "relative_path": rel_str,
                            "size_bytes": target.stat().st_size,
                            "sha256": _sha256_file(target),
                        }
                    )

        manifest = {
            "created_at": datetime.now(timezone.utc).isoformat(),
            "format_version": "1.0.0",
            "total_files": len(files_manifest),
            "files": files_manifest,
        }
        (staging / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

        with tarfile.open(archive_path, "w:gz") as tar:
            for item in sorted(staging.rglob("*")):
                tar.add(item, arcname=item.relative_to(staging).as_posix(), recursive=False)

    return archive_path


def restore_backup(
    archive_path: Path,
    target_db_path: Path,
    target_graph_path: Path,
    target_uploads_dir: Path,
    verify_checksums: bool = True,
) -> Dict[str, Any]:
    """Restore a NexusAI tar.gz backup into target paths after SHA-256 verification."""
    archive_path = Path(archive_path)
    if not archive_path.exists():
        raise FileNotFoundError(f"Backup archive not found: {archive_path}")

    with tempfile.TemporaryDirectory() as tmp:
        extract_dir = Path(tmp) / "extracted"
        extract_dir.mkdir(parents=True, exist_ok=True)

        with tarfile.open(archive_path, "r:gz") as tar:
            base_resolved = extract_dir.resolve()
            for member in tar.getmembers():
                dest = (extract_dir / member.name).resolve()
                if not str(dest).startswith(str(base_resolved)):
                    raise ValueError(f"Unsafe archive entry path blocked: {member.name}")
            tar.extractall(extract_dir, filter="data")

        manifest_path = extract_dir / "manifest.json"
        if not manifest_path.exists():
            raise ValueError("Invalid backup archive: missing manifest.json")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

        if verify_checksums:
            for entry in manifest.get("files", []):
                candidate = extract_dir / entry["relative_path"]
                if not candidate.exists():
                    raise ValueError(f"Missing archived file listed in manifest: {entry['relative_path']}")
                actual_hash = _sha256_file(candidate)
                if actual_hash != entry["sha256"]:
                    raise ValueError(f"Checksum mismatch for {entry['relative_path']}")

        restored_items: List[str] = []
        src_db = extract_dir / "nexusai.db"
        if src_db.exists():
            target_db_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_db, target_db_path)
            restored_items.append("database")

        src_graph = extract_dir / "knowledge_graph.json"
        if src_graph.exists():
            target_graph_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_graph, target_graph_path)
            restored_items.append("knowledge_graph")

        src_uploads = extract_dir / "uploads"
        if src_uploads.exists():
            target_uploads_dir.mkdir(parents=True, exist_ok=True)
            for item in src_uploads.rglob("*"):
                if item.is_file():
                    rel = item.relative_to(src_uploads)
                    dest = target_uploads_dir / rel
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(item, dest)
            restored_items.append("uploads")

        return {
            "status": "restored",
            "created_at": manifest.get("created_at"),
            "restored_items": restored_items,
            "verified_files": len(manifest.get("files", [])),
        }


def main() -> None:
    parser = argparse.ArgumentParser(description="NexusAI Backup & Restore Utility")
    sub = parser.add_subparsers(dest="command", required=True)

    b_cmd = sub.add_parser("backup", help="Create a verified backup archive")
    b_cmd.add_argument("--backup-dir", type=Path, default=Path("backups"))
    b_cmd.add_argument("--db", type=Path, default=Path("nexusai.db"))
    b_cmd.add_argument("--graph", type=Path, default=Path("data/knowledge_graph.json"))
    b_cmd.add_argument("--uploads", type=Path, default=Path("data/uploads"))

    r_cmd = sub.add_parser("restore", help="Restore a verified backup archive")
    r_cmd.add_argument("archive", type=Path)
    r_cmd.add_argument("--db", type=Path, default=Path("nexusai.db"))
    r_cmd.add_argument("--graph", type=Path, default=Path("data/knowledge_graph.json"))
    r_cmd.add_argument("--uploads", type=Path, default=Path("data/uploads"))

    args = parser.parse_args()
    if args.command == "backup":
        archive = create_backup(args.backup_dir, args.db, args.graph, args.uploads)
        print(json.dumps({"status": "created", "archive": str(archive)}))
    elif args.command == "restore":
        result = restore_backup(args.archive, args.db, args.graph, args.uploads)
        print(json.dumps(result))


if __name__ == "__main__":
    main()
