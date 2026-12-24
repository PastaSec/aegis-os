from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

from aegis.knowledge import ROOT


PLUGINS_DIR = ROOT / "plugins"
PLUGIN_MANIFEST = "plugin.yaml"

REQUIRED_FIELDS = ("id", "name", "version")
ALLOWED_STATUSES = {"experimental", "available", "disabled"}
DEFAULT_STATUS = "experimental"


@dataclass
class Plugin:
    plugin_id: str
    name: str
    version: str
    description: str = ""
    icon: str = ""
    status: str = DEFAULT_STATUS
    category: str = ""
    entry: str = ""
    capability: str = ""
    search: str = ""
    path: Path | None = None

    @property
    def is_disabled(self) -> bool:
        return self.status == "disabled"

    @property
    def has_screen(self) -> bool:
        return bool(self.entry) and not self.is_disabled


def validate_plugin_manifest(data: object) -> list[str]:
    """Return a list of human-readable errors for a plugin manifest.

    An empty list means the manifest is structurally valid. This performs
    metadata validation only; no plugin code is inspected or executed.
    """
    if not isinstance(data, dict):
        return ["plugin.yaml root must be a mapping"]

    errors: list[str] = []
    for field_name in REQUIRED_FIELDS:
        if not str(data.get(field_name) or "").strip():
            errors.append(f"required field missing or empty: {field_name}")

    status = str(data.get("status") or "").strip()
    if status and status not in ALLOWED_STATUSES:
        allowed = ", ".join(sorted(ALLOWED_STATUSES))
        errors.append(f"status should be one of: {allowed}")

    for key in ("entry", "search"):
        value = str(data.get(key) or "").strip()
        if value and entry_error(value):
            errors.append(f"{key}: {entry_error(value)}")

    return errors


def entry_error(entry: str) -> str:
    """Return an error for a malformed ``entry`` value, or "" when valid.

    ``entry`` is ``<file>.py:<factory>`` relative to the plugin directory. It may
    not leave the plugin directory.
    """
    file_part, _, factory = entry.partition(":")
    if not file_part.endswith(".py") or not factory.isidentifier():
        return "entry should look like: plugin.py:create_screen"
    parts = Path(file_part).parts
    if Path(file_part).is_absolute() or ".." in parts or file_part.startswith(("/", "\\")):
        return "entry must stay inside the plugin directory"
    return ""


def load_plugin(plugin_dir: Path) -> Plugin | None:
    """Load a single plugin from its directory.

    Returns None when the manifest is missing, unreadable, or invalid, so a
    broken plugin is skipped rather than breaking Runtime startup.
    """
    manifest_path = plugin_dir / PLUGIN_MANIFEST
    if not manifest_path.exists():
        return None

    try:
        data = yaml.safe_load(manifest_path.read_text(encoding="utf-8")) or {}
    except Exception:
        return None

    if validate_plugin_manifest(data):
        return None

    status = str(data.get("status") or "").strip() or DEFAULT_STATUS

    return Plugin(
        plugin_id=str(data.get("id")).strip(),
        name=str(data.get("name")).strip(),
        version=str(data.get("version")).strip(),
        description=str(data.get("description") or "").strip(),
        icon=str(data.get("icon") or "").strip(),
        status=status,
        category=str(data.get("category") or "").strip(),
        entry=str(data.get("entry") or "").strip(),
        capability=str(data.get("capability") or "").strip().lower(),
        search=str(data.get("search") or "").strip(),
        path=plugin_dir,
    )


def discover_plugins(root: Path = PLUGINS_DIR) -> list[Plugin]:
    """Discover installed plugins under ``root``.

    Discovery never raises: unreadable directories, dotfiles, and invalid
    plugins are skipped. Plugin ids are unique (case-insensitive): when two
    directories declare the same id, the first in directory order wins and
    later duplicates are skipped. Results are sorted by plugin id.
    """
    try:
        if not root.exists() or not root.is_dir():
            return []
        children = sorted(root.iterdir())
    except Exception:
        return []

    plugins: list[Plugin] = []
    seen_ids: set[str] = set()
    for child in children:
        try:
            if not child.is_dir() or child.name.startswith("."):
                continue
            plugin = load_plugin(child)
        except Exception:
            plugin = None
        if not plugin:
            continue
        key = plugin.plugin_id.lower()
        if key in seen_ids:
            continue
        seen_ids.add(key)
        plugins.append(plugin)

    plugins.sort(key=lambda plugin: plugin.plugin_id.lower())
    return plugins
