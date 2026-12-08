import json
import pytest
from recovery.assets import write_json
from recovery.backup import backup_manifest, verify_archive


def test_backup_manifest_and_checksum(tmp_path):
    archive = tmp_path / "sample.dump"
    archive.write_bytes(b"test-only-not-a-real-dump")
    manifest = backup_manifest(archive, kind="native-offline-dump", database_id="test-id")
    path = tmp_path / "manifest.json"
    write_json(path, manifest)
    assert verify_archive(archive, path) == manifest
    assert manifest["contains_credentials"] is False
    archive.write_bytes(b"corrupted")
    with pytest.raises(ValueError):
        verify_archive(archive, path)


@pytest.mark.parametrize("runtime", [{"running": True, "clean_shutdown": False},
                                    {"running": False, "clean_shutdown": False}])
def test_native_dump_refuses_unclean_or_running_store(tmp_path, monkeypatch, runtime):
    from recovery.backup import native_dump
    home = tmp_path / "home"
    write_json(home / "runtime.json", runtime)
    monkeypatch.setattr("recovery.backup.read_config", lambda _: {"home": str(home)})
    with pytest.raises(ValueError, match="verified clean"):
        native_dump(tmp_path / "unused.local.json", lambda *args: pytest.fail("Unsafe dump attempted"))
