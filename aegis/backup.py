"""Backup and restore of operator data (journal, inventory, comms, nav, state).

Backups are ordinary ``.tar.gz`` files that any computer can open. Restore is
deliberately cautious:

- every archive member is checked: only regular files and folders inside the
  known data folders, no absolute paths, no ``..``, no links or devices;
- a safety backup of the current data is written first, so a restore can be
  undone;
- files in the backup replace current files; files that exist only on the unit
  are kept (restore never deletes).
"""
from __future__ import annotations

import tarfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path, PurePosixPath


DATA_ITEMS = ("journal", "inventory", "comms", "nav", "state/operator.json", "state/settings.yaml")
ARCHIVE_PREFIX = "aegis-backup"
BACKUP_FOLDER = "aegis-backups"
MAX_MEMBER_BYTES = 64 * 1024 * 1024
ALLOWED_TOP_LEVEL = {"journal", "inventory", "comms", "nav", "state"}


class BackupError(Exception):
    """A backup could not be created or safely restored."""


@dataclass
class BackupInfo:
    path: Path
    files: int
    size_bytes: int


def _safe_unit(unit_name: str) -> str:
    cleaned = "".join(ch if ch.isalnum() or ch in "-_" else "-" for ch in unit_name.strip())
    return cleaned.strip("-") or "AEGIS"


def create_backup(root: Path, destination: Path, unit_name: str = "AEGIS",
                  now: datetime | None = None) -> BackupInfo:
    """Write ``aegis-backup-<unit>-<time>.tar.gz`` into ``destination``."""
    now = now or datetime.now()
    destination.mkdir(parents=True, exist_ok=True)
    name = f"{ARCHIVE_PREFIX}-{_safe_unit(unit_name)}-{now.strftime('%Y%m%d-%H%M%S')}.tar.gz"
    target = destination / name
    files = 0
    with tarfile.open(target, "w:gz") as archive:
        for item in DATA_ITEMS:
            source = root / item
            if not source.exists():
                continue
            paths = [source] if source.is_file() else sorted(p for p in source.rglob("*") if p.is_file())
            for path in paths:
                if path.is_symlink():
                    continue
                archive.add(path, arcname=path.relative_to(root).as_posix(), recursive=False)
                files += 1
    return BackupInfo(target, files, target.stat().st_size)


def list_backups(folder: Path) -> list[Path]:
    if not folder.exists():
        return []
    return sorted(folder.glob(f"{ARCHIVE_PREFIX}-*.tar.gz"), reverse=True)


def _check_member(member: tarfile.TarInfo) -> PurePosixPath:
    path = PurePosixPath(member.name)
    if path.is_absolute() or ".." in path.parts or not path.parts:
        raise BackupError(f"unsafe path in backup: {member.name}")
    if path.parts[0] not in ALLOWED_TOP_LEVEL:
        raise BackupError(f"unexpected folder in backup: {path.parts[0]}")
    if not (member.isfile() or member.isdir()):
        raise BackupError(f"links and devices are not allowed: {member.name}")
    if member.size > MAX_MEMBER_BYTES:
        raise BackupError(f"file too large: {member.name}")
    return path


def inspect_backup(archive_path: Path) -> list[PurePosixPath]:
    """Validate every member; return the file paths it would restore."""
    try:
        with tarfile.open(archive_path, "r:gz") as archive:
            checked = [(member, _check_member(member)) for member in archive.getmembers()]
        return [path for member, path in checked if member.isfile()]
    except (tarfile.TarError, OSError) as exc:
        raise BackupError(f"not a readable AEGIS backup ({type(exc).__name__})") from exc


def restore_backup(archive_path: Path, root: Path, safety_folder: Path,
                   unit_name: str = "AEGIS", now: datetime | None = None) -> tuple[int, BackupInfo]:
    """Restore files from ``archive_path`` into ``root``. Returns (restored, safety backup)."""
    inspect_backup(archive_path)
    safety = create_backup(root, safety_folder, f"{unit_name}-before-restore", now)
    restored = 0
    with tarfile.open(archive_path, "r:gz") as archive:
        for member in archive.getmembers():
            relative = _check_member(member)
            target = root.joinpath(*relative.parts)
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            handle = archive.extractfile(member)
            if handle is None:
                continue
            data = handle.read(MAX_MEMBER_BYTES + 1)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            restored += 1
    return restored, safety


def backup_summary(archive_path: Path) -> str:
    paths = inspect_backup(archive_path)
    counts: dict[str, int] = {}
    for path in paths:
        counts[path.parts[0]] = counts.get(path.parts[0], 0) + 1
    return ", ".join(f"{name}: {count}" for name, count in sorted(counts.items())) or "empty"

