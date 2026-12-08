"""Offline native dump manifests and checksummed logical reconstruction packages."""
import json
import platform
import shutil
import subprocess
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from recovery.assets import ARTIFACTS, BACKEND, BASELINE, ROOT, sha256, verify_originals, write_json
from recovery.graph import LOCAL, SERVER_VERSION, read_config


def timestamp():
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")


def backup_manifest(archive, *, kind, database_id=None):
    archive = Path(archive)
    return {"format_version": 1, "created_utc": datetime.now(timezone.utc).isoformat(),
            "kind": kind, "archive": archive.name, "bytes": archive.stat().st_size,
            "sha256": sha256(archive), "neo4j_version": SERVER_VERSION if kind == "native-offline-dump" else None,
            "database_id": database_id, "database": "neo4j" if kind == "native-offline-dump" else None,
            "original_assets": verify_originals(), "contains_credentials": False}


def verify_archive(archive, manifest):
    metadata = json.loads(Path(manifest).read_text(encoding="utf-8"))
    if Path(archive).name != metadata["archive"] or sha256(archive) != metadata["sha256"] or Path(archive).stat().st_size != metadata["bytes"]:
        raise ValueError("Backup checksum/size verification failed")
    return metadata


def logical_package():
    verify_originals()
    directory = LOCAL / "backups"
    directory.mkdir(parents=True, exist_ok=True)
    archive = directory / f"crime-intel-logical-{timestamp()}.zip"
    sources = [(BACKEND / name, "crime-intelligence-platform/" + name) for name in BASELINE]
    sources.append((ROOT / ".gitignore", ".gitignore"))
    sources += [(p, p.relative_to(ROOT).as_posix()) for p in (ROOT / "recovery").rglob("*")
                if p.is_file() and p.suffix in {".py", ".json", ".md", ".txt", ".ps1", ".cypher", ".example", ".in", ".lock", ".java"}
                and not any(x in p.parts for x in ("logs", "__pycache__", ".pytest_cache"))
                and ".local." not in p.name and p.name != "backup-results.json"]
    with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED) as bundle:
        for source, name in sources:
            bundle.write(source, name)
        bundle.writestr("TRUST.txt", "Contains trusted owner-controlled legacy model. Do not deserialize models from untrusted copies.\n")
    manifest = backup_manifest(archive, kind="logical-reconstruction")
    write_json(archive.with_suffix(".manifest.json"), manifest)
    verify_archive(archive, archive.with_suffix(".manifest.json"))
    with zipfile.ZipFile(archive) as bundle:
        if bundle.testzip() is not None:
            raise ValueError("Logical archive CRC failure")
    return {"archive": archive.relative_to(ROOT).as_posix(), "sha256": manifest["sha256"], "bytes": manifest["bytes"]}


def native_dump(config_path, admin_runner):
    config = read_config(config_path)
    # admin_runner requires this instance to be stopped; Neo4j also enforces an offline store lock.
    home = Path(config["home"])
    if (home / "runtime.json").exists():
        runtime = json.loads((home / "runtime.json").read_text())
        if runtime.get("running") or not runtime.get("clean_shutdown"):
            raise ValueError("A verified clean database shutdown is required before an offline dump")
    else:
        raise ValueError("Missing verified database lifecycle state")
    directory = LOCAL / "backups" / f"native-{config['role']}-{timestamp()}"
    directory.mkdir(parents=True, exist_ok=False)
    admin_runner(home, ["database", "dump", config["database"], f"--to-path={directory}"])
    archive = directory / "neo4j.dump"
    manifest = backup_manifest(archive, kind="native-offline-dump", database_id=config["database_id"])
    write_json(directory / "manifest.json", manifest)
    verify_archive(archive, directory / "manifest.json")
    return {"archive": archive.relative_to(ROOT).as_posix(), "manifest": (directory / "manifest.json").relative_to(ROOT).as_posix(),
            "sha256": manifest["sha256"], "bytes": manifest["bytes"]}
