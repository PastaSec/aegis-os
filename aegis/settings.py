"""Operator settings and community profiles. Plain YAML, no code changes needed.

- ``state/settings.yaml`` (operator, git-ignored): unit name and active profile.
- ``profiles/<id>.yaml`` (shipped, community-editable): Home order and starter
  folders for a role such as Family, CERT, ARES, SAR, or Vehicle.

Profiles may reorder the Home menu but never remove a capability: any Home
item a profile does not mention keeps its default position after the listed
ones.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

from aegis.knowledge import ROOT


SETTINGS_PATH = ROOT / "state" / "settings.yaml"
PROFILES_DIR = ROOT / "profiles"
DEFAULT_UNIT_NAME = "AEGIS"


@dataclass
class Settings:
    unit_name: str = DEFAULT_UNIT_NAME
    profile: str = ""


@dataclass
class Profile:
    profile_id: str
    name: str
    description: str = ""
    home_order: list[str] = field(default_factory=list)
    journal_categories: list[str] = field(default_factory=list)
    inventory_categories: list[str] = field(default_factory=list)
    featured_packs: list[str] = field(default_factory=list)


def _read_yaml(path: Path) -> dict:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def _string_list(value: object) -> list[str]:
    return [str(item).strip() for item in value if str(item).strip()] if isinstance(value, list) else []


def load_settings(path: Path | None = None) -> Settings:
    data = _read_yaml(path or SETTINGS_PATH)
    return Settings(
        unit_name=str(data.get("unit_name") or DEFAULT_UNIT_NAME).strip()[:24] or DEFAULT_UNIT_NAME,
        profile=str(data.get("profile") or "").strip(),
    )


def save_settings(settings: Settings, path: Path | None = None) -> None:
    target = path or SETTINGS_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    body = yaml.safe_dump({"unit_name": settings.unit_name, "profile": settings.profile}, sort_keys=False)
    target.write_text("# AEGIS operator settings (edit from Plugins > Setup)\n" + body, encoding="utf-8")


def load_profiles(folder: Path | None = None) -> list[Profile]:
    folder = folder or PROFILES_DIR
    profiles = []
    for path in sorted(folder.glob("*.yaml")) if folder.exists() else []:
        data = _read_yaml(path)
        if not data.get("name"):
            continue
        profiles.append(Profile(
            profile_id=path.stem,
            name=str(data["name"]).strip(),
            description=str(data.get("description") or "").strip(),
            home_order=_string_list(data.get("home_order")),
            journal_categories=_string_list(data.get("journal_categories")),
            inventory_categories=_string_list(data.get("inventory_categories")),
            featured_packs=_string_list(data.get("featured_packs")),
        ))
    return profiles


def find_profile(profile_id: str, folder: Path | None = None) -> Profile | None:
    return next((p for p in load_profiles(folder) if p.profile_id == profile_id), None)


def ordered_home_items(default_items: list[str], profile: Profile | None) -> list[str]:
    """Apply a profile's Home order without ever dropping a default item."""
    if not profile or not profile.home_order:
        return list(default_items)
    listed = [item for item in profile.home_order if item in default_items]
    seen = set(listed)
    return listed + [item for item in default_items if item not in seen]


def safe_folder_name(name: str) -> str:
    cleaned = "".join(ch if ch.isalnum() or ch in "-_" else "-" for ch in name.strip().lower())
    return cleaned.strip("-") or "general"


def create_starter_folders(profile: Profile, journal_root: Path, inventory_root: Path) -> list[str]:
    """Create the profile's journal and inventory categories. Never deletes."""
    created = []
    for root, names in ((journal_root, profile.journal_categories), (inventory_root, profile.inventory_categories)):
        for name in names:
            folder = root / safe_folder_name(name)
            if not folder.exists():
                folder.mkdir(parents=True)
                created.append(f"{root.name}/{folder.name}")
    return created
