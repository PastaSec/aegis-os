"""AEGIS Setup plugin: unit name, community profiles, and USB Knowledge Pack install.

USB install copies content only. Allowed file types are plain content
(Markdown, text, YAML, JSON, images); anything else, including scripts and
symlinks, is skipped. An existing pack is moved to state/pack-backups/ first,
so an install can always be undone by moving the folder back.
"""
from __future__ import annotations

import os
import re
import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import yaml

from aegis import backup as backup_service
from aegis import settings as settings_service
from aegis.plugin_api import PluginContext
from aegis.plugin_kit import FormField, FormPage, ListPage, MenuItem, MenuPage, Page, PageStack, TextPage


USB_FOLDER = "aegis-packs"
SCAN_ROOTS = [Path("/media"), Path("/mnt"), Path("/run/media")]
SCAN_DEPTH = 3
ALLOWED_SUFFIXES = {".md", ".markdown", ".txt", ".yaml", ".yml", ".json", ".png", ".jpg", ".jpeg", ".gif"}
PACK_ID = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
USB_HELP = f"""To install Knowledge Packs from a USB drive:

1. On any computer, make a folder named {USB_FOLDER} on the drive.
2. Copy each pack folder into it (each has manifest.yaml and docs/).
3. Plug the drive into AEGIS and choose Install Packs from USB.

Only content files are copied (Markdown, text, YAML, JSON, images). Packs built with AEGIS Foundry are ready to copy."""


# ---------------------------------------------------------------- USB packs

@dataclass
class UsbPack:
    pack_id: str
    name: str
    version: str
    source: Path
    documents: int


def find_usb_packs(roots: list[Path] | None = None) -> list[UsbPack]:
    packs: dict[str, UsbPack] = {}
    for root in roots if roots is not None else SCAN_ROOTS:
        for folder in _find_pack_folders(root):
            for candidate in sorted(folder.iterdir()):
                pack = read_usb_pack(candidate)
                if pack and pack.pack_id not in packs:
                    packs[pack.pack_id] = pack
    return sorted(packs.values(), key=lambda p: p.pack_id)


def _find_pack_folders(root: Path) -> list[Path]:
    found, frontier = [], [root]
    for _ in range(SCAN_DEPTH):
        next_frontier = []
        for folder in frontier:
            try:
                children = [c for c in folder.iterdir() if c.is_dir() and not c.is_symlink()]
            except OSError:
                continue
            for child in children:
                (found if child.name == USB_FOLDER else next_frontier).append(child)
        frontier = next_frontier
    return found


def read_usb_pack(folder: Path) -> UsbPack | None:
    try:
        if folder.is_symlink() or not (folder / "manifest.yaml").is_file() or not (folder / "docs").is_dir():
            return None
        data = yaml.safe_load((folder / "manifest.yaml").read_text(encoding="utf-8")) or {}
    except Exception:
        return None
    if not isinstance(data, dict):
        return None
    pack_id = str(data.get("id") or "").strip().lower()
    if not PACK_ID.match(pack_id) or not str(data.get("name") or "").strip():
        return None
    documents = sum(1 for p in (folder / "docs").rglob("*.md") if not p.is_symlink())
    return UsbPack(pack_id, str(data["name"]).strip(), str(data.get("version") or ""), folder, documents)


def install_pack(pack: UsbPack, packs_dir: Path, backups_dir: Path, now: datetime | None = None) -> tuple[int, int, Path | None]:
    """Copy a pack's content into packs_dir/<id>. Returns (copied, skipped, backup)."""
    staging = packs_dir / f".{pack.pack_id}.installing"
    if staging.exists():
        shutil.rmtree(staging)
    copied = skipped = 0
    for path in sorted(pack.source.rglob("*")):
        if path.is_symlink() or not path.is_file():
            skipped += path.is_symlink()
            continue
        if path.suffix.lower() not in ALLOWED_SUFFIXES:
            skipped += 1
            continue
        target = staging / path.relative_to(pack.source)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
        copied += 1
    destination = packs_dir / pack.pack_id
    backup = None
    if destination.exists():
        stamp = (now or datetime.now()).strftime("%Y%m%d-%H%M%S")
        backups_dir.mkdir(parents=True, exist_ok=True)
        backup = backups_dir / f"{pack.pack_id}-{stamp}"
        shutil.move(str(destination), str(backup))
    staging.rename(destination)
    return copied, skipped, backup


def find_usb_drives(roots: list[Path] | None = None) -> list[Path]:
    """Mounted removable drives: mount points one or two levels under the roots."""
    drives = []
    for root in roots if roots is not None else SCAN_ROOTS:
        try:
            children = sorted(c for c in root.iterdir() if c.is_dir())
        except OSError:
            continue
        for child in children:
            if os.path.ismount(child):
                drives.append(child)
                continue
            try:
                drives += sorted(g for g in child.iterdir() if g.is_dir() and os.path.ismount(g))
            except OSError:
                continue
    return drives


# ---------------------------------------------------------------- pages

class Setup:
    def __init__(self, ctx: PluginContext) -> None:
        self.ctx = ctx
        self.root = ctx.user_root or ctx.root

    def unit_name_form(self) -> Page:
        current = settings_service.load_settings()

        def submit(values: dict[str, str]) -> Page:
            current.unit_name = values["name"][:24]
            settings_service.save_settings(current)
            return TextPage("Saved", f"Unit name: {current.unit_name}", "Setup")
        return FormPage("Unit Name", [FormField("name", "Unit name", value=current.unit_name, required=True,
                                                hint="Shown on the System screen, e.g. FAMILY-1 or CERT-TEAM-3")], submit)

    def apply_profile(self, profile: settings_service.Profile) -> Page:
        current = settings_service.load_settings()
        current.profile = profile.profile_id
        settings_service.save_settings(current)
        from aegis import inventory, journal

        created = settings_service.create_starter_folders(profile, journal.JOURNAL, inventory.INVENTORY)
        lines = [f"Profile: {profile.name}", "", "Home menu order updated."]
        lines += ["Created: " + ", ".join(created)] if created else ["Starter folders already exist."]
        if profile.featured_packs:
            lines += ["", "Suggested packs: " + ", ".join(profile.featured_packs)]
        return TextPage("Applied", "\n".join(lines), "Profile")

    def profiles_page(self) -> Page:
        active = settings_service.load_settings().profile

        def profile_page(profile: settings_service.Profile) -> Page:
            details = [profile.description, "", "Home: " + ", ".join(profile.home_order),
                       "Journal: " + ", ".join(profile.journal_categories),
                       "Inventory: " + ", ".join(profile.inventory_categories)]
            return MenuPage(profile.name, [MenuItem("Apply Profile", lambda: self.apply_profile(profile))],
                            intro="\n".join(details))

        def rows():
            return [(f"{p.name}{' (active)' if p.profile_id == active else ''}", lambda p=p: profile_page(p))
                    for p in settings_service.load_profiles()]
        return ListPage("Profiles", rows, empty="No profiles found in profiles/.")

    def usb_page(self) -> Page:
        from aegis.knowledge import PACKS_DIR

        def pack_page(pack: UsbPack) -> Page:
            installed = (PACKS_DIR / pack.pack_id).exists()

            def install() -> Page:
                copied, skipped, backup = install_pack(pack, PACKS_DIR, self.ctx.root / "state" / "pack-backups")
                text = f"Installed {pack.name}.\nFiles copied: {copied}\nSkipped (not content): {skipped}"
                if backup:
                    text += f"\nPrevious version saved to:\n{backup.relative_to(self.ctx.root)}"
                return TextPage("Installed", text + "\n\nPress R on Home to reload packs.", "USB Install")

            intro = f"{pack.documents} documents, version {pack.version or '-'}\nFrom: {pack.source}"
            label = "Replace Installed Pack" if installed else "Install Pack"
            return MenuPage(pack.name, [MenuItem(label, install)], intro=intro)

        def rows():
            return [(f"{p.name} ({p.pack_id})", lambda p=p: pack_page(p)) for p in find_usb_packs()]
        return ListPage("USB Packs", rows, empty=f"No packs found. Put packs in an {USB_FOLDER} folder on a USB drive. See USB Help.")

    def backup_page(self) -> Page:
        def drive_rows():
            return [(str(drive), lambda d=drive: self._backup_to(d)) for d in find_usb_drives()]
        return ListPage("Backup To", drive_rows, empty="No USB drive found. Plug one in and press R.")

    def _backup_to(self, drive: Path) -> Page:
        unit = settings_service.load_settings().unit_name
        try:
            info = backup_service.create_backup(self.ctx.root, drive / backup_service.BACKUP_FOLDER, unit)
        except OSError as exc:
            return TextPage("Backup Failed", f"Could not write to {drive} ({type(exc).__name__}).", "Backup")
        text = (f"{info.path.name}\nFiles: {info.files}\nSize: {info.size_bytes // 1024} KB\n\n"
                "Keep this drive somewhere safe.")
        return TextPage("Backup Saved", text, "Backup")

    def restore_page(self) -> Page:
        def backup_page(archive: Path) -> Page:
            try:
                summary = backup_service.backup_summary(archive)
            except backup_service.BackupError as exc:
                return TextPage("Cannot Restore", str(exc), "Restore")
            return MenuPage(archive.name, [MenuItem("Restore This Backup", lambda: self._restore(archive))],
                            intro=f"Contains {summary}.\nCurrent data is backed up first; restore never deletes files.")

        def rows():
            archives = []
            for drive in find_usb_drives():
                archives += backup_service.list_backups(drive / backup_service.BACKUP_FOLDER)
            return [(a.name, lambda a=a: backup_page(a)) for a in archives]
        return ListPage("Backups", rows, empty="No AEGIS backups found on USB drives.")

    def _restore(self, archive: Path) -> Page:
        unit = settings_service.load_settings().unit_name
        try:
            restored, safety = backup_service.restore_backup(
                archive, self.ctx.root, self.ctx.root / "state" / "restore-safety", unit)
        except backup_service.BackupError as exc:
            return TextPage("Restore Stopped", f"{exc}\n\nNothing was changed.", "Restore")
        text = (f"Restored {restored} files.\nPrevious data saved as:\n"
                f"state/restore-safety/{safety.path.name}\n\nPress R on Home to reload.")
        return TextPage("Restored", text, "Restore")

    def root_page(self) -> Page:
        return SetupRoot(self)


class SetupRoot(MenuPage):
    """Setup menu whose header shows the current unit name and profile."""

    def __init__(self, setup: Setup) -> None:
        super().__init__("Setup", [
            MenuItem("Unit Name", setup.unit_name_form),
            MenuItem("Profile", setup.profiles_page),
            MenuItem("Install Packs from USB", setup.usb_page),
            MenuItem("Backup to USB", setup.backup_page),
            MenuItem("Restore from USB", setup.restore_page),
            MenuItem("USB Help", lambda: TextPage("USB Packs", USB_HELP, "Help")),
        ])
        self.on_resume()

    def on_resume(self) -> None:
        current = settings_service.load_settings()
        profile = settings_service.find_profile(current.profile)
        self.intro = f"Unit: {current.unit_name}\nProfile: {profile.name if profile else 'Default'}"


def create_screen(ctx: PluginContext) -> PageStack:
    return PageStack(Setup(ctx).root_page())
