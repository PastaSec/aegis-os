"""Public contract between AEGIS Runtime and plugin code.

Plugins import from this module only (plus the standard library and Runtime
services they need). See docs/PLUGIN_SPEC.md.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, runtime_checkable


@dataclass(frozen=True)
class PluginContext:
    """What the Runtime gives a plugin when its screen is created."""

    plugin_id: str
    plugin_dir: Path
    data_dir: Path
    root: Path
    runtime_version: str
    user_root: Path | None = None

    def user_dir(self, name: str) -> Path:
        """Folder for operator data the plugin owns, e.g. ``comms/``.

        Operator data lives beside journal/ and inventory/ so it is plain,
        backed up together, and easy to edit over SSH.
        """
        return (self.user_root or self.root) / name

    def ensure_data_dir(self) -> Path:
        """Create and return the plugin's private, plain-file data folder."""
        self.data_dir.mkdir(parents=True, exist_ok=True)
        return self.data_dir


@runtime_checkable
class PluginScreen(Protocol):
    """Minimum a plugin screen must implement.

    Optional methods the Runtime calls when present:

    - ``status() -> str``: status line under the title.
    - ``footer() -> str``: key hint line.
    - ``item_count() -> int``: number of selectable rows (default 0).
    - ``select(index: int) -> None``: Enter pressed on a row.
    - ``refresh() -> None``: R pressed.
    """

    def render(self, selected: int) -> str:
        ...
