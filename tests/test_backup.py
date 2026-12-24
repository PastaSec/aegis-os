import io
import sys
import tarfile
from datetime import datetime

import pytest

from aegis import backup
from aegis.plugin_host import PluginHost, build_context
from aegis.plugins import discover_plugins


def make_unit(root):
    (root / "journal" / "daily").mkdir(parents=True)
    (root / "journal" / "daily" / "a.md").write_text("# day one\n", encoding="utf-8")
    (root / "inventory" / "water").mkdir(parents=True)
    (root / "inventory" / "water" / "w.md").write_text("Quantity: 5\n", encoding="utf-8")
    (root / "comms").mkdir()
    (root / "comms" / "contacts.yaml").write_text("contacts: []\n", encoding="utf-8")
    (root / "state").mkdir()
    (root / "state" / "settings.yaml").write_text("unit_name: X\n", encoding="utf-8")
    (root / "knowledge").mkdir()
    (root / "knowledge" / "big.md").write_text("not backed up", encoding="utf-8")


def test_backup_contains_operator_data_only(tmp_path):
    unit = tmp_path / "unit"
    make_unit(unit)
    info = backup.create_backup(unit, tmp_path / "usb", "CERT 3!", datetime(2026, 12, 24, 8, 0, 0))
    assert info.path.name == "aegis-backup-CERT-3-20261224-080000.tar.gz"
    names = {str(p) for p in backup.inspect_backup(info.path)}
    assert names == {"journal/daily/a.md", "inventory/water/w.md", "comms/contacts.yaml", "state/settings.yaml"}
    assert info.files == 4
    assert backup.list_backups(tmp_path / "usb") == [info.path]


def test_restore_replaces_keeps_extras_and_writes_safety_copy(tmp_path):
    unit = tmp_path / "unit"
    make_unit(unit)
    info = backup.create_backup(unit, tmp_path / "usb", "X")
    (unit / "journal" / "daily" / "a.md").write_text("changed\n", encoding="utf-8")
    (unit / "journal" / "daily" / "new.md").write_text("only on unit\n", encoding="utf-8")

    restored, safety = backup.restore_backup(info.path, unit, unit / "state" / "restore-safety", "X",
                                             datetime(2026, 12, 24, 9, 0, 0))
    assert restored == 4
    assert (unit / "journal" / "daily" / "a.md").read_text(encoding="utf-8") == "# day one\n"
    assert (unit / "journal" / "daily" / "new.md").exists(), "restore never deletes"
    assert "journal/daily/new.md" in {str(p) for p in backup.inspect_backup(safety.path)}


def evil_archive(tmp_path, name, *, member_type=tarfile.REGTYPE, linkname=""):
    path = tmp_path / "evil.tar.gz"
    with tarfile.open(path, "w:gz") as archive:
        info = tarfile.TarInfo(name)
        info.type = member_type
        info.linkname = linkname
        data = b"pwned"
        info.size = len(data) if member_type == tarfile.REGTYPE else 0
        archive.addfile(info, io.BytesIO(data) if member_type == tarfile.REGTYPE else None)
    return path


@pytest.mark.parametrize("name, kind, link", [
    ("../outside.txt", tarfile.REGTYPE, ""),
    ("/etc/passwd", tarfile.REGTYPE, ""),
    ("aegis/dashboard.py", tarfile.REGTYPE, ""),
    ("journal/link", tarfile.SYMTYPE, "/etc/passwd"),
    ("journal/hard", tarfile.LNKTYPE, "journal/a.md"),
])
def test_malicious_archives_are_refused_and_nothing_changes(tmp_path, name, kind, link):
    unit = tmp_path / "unit"
    make_unit(unit)
    archive = evil_archive(tmp_path, name, member_type=kind, linkname=link)
    with pytest.raises(backup.BackupError):
        backup.restore_backup(archive, unit, unit / "state" / "restore-safety")
    assert not (tmp_path / "outside.txt").exists()
    assert not (unit / "state" / "restore-safety").exists(), "refused before any change"


def test_not_a_backup_is_a_clear_error(tmp_path):
    junk = tmp_path / "aegis-backup-junk.tar.gz"
    junk.write_bytes(b"not a tarball")
    with pytest.raises(backup.BackupError):
        backup.inspect_backup(junk)


def test_setup_backup_and_restore_pages(tmp_path, monkeypatch):
    plugin = next(p for p in discover_plugins() if p.plugin_id == "setup")
    PluginHost().open(plugin)
    mod = sys.modules["aegis_plugin_setup"]
    unit = tmp_path / "unit"
    make_unit(unit)
    usb = tmp_path / "usb"
    usb.mkdir()
    monkeypatch.setattr(mod, "find_usb_drives", lambda roots=None: [usb])
    from dataclasses import replace

    ctx = replace(build_context(plugin), root=unit)

    setup = mod.Setup(ctx)
    saved = setup._backup_to(usb)
    assert saved.title == "Backup Saved"
    (archive,) = backup.list_backups(usb / backup.BACKUP_FOLDER)
    restore_list = setup.restore_page()
    assert restore_list.rows and restore_list.rows[0][0] == archive.name
    result = setup._restore(archive)
    assert result.title == "Restored"
