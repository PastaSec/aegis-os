"""Guarded loading and execution of plugin screens.

Plugin code is imported lazily, the first time the operator opens the plugin.
Every call into plugin code is wrapped: an exception marks the plugin failed for
the session, is written to the technical log, and is shown to the operator as a
single calm line. A plugin can never stop the Runtime.
"""
from __future__ import annotations

import importlib.util
import sys
from dataclasses import dataclass, field
from typing import Any, Callable

from aegis.knowledge import ROOT
from aegis.log import friendly_error, log_exception
from aegis.plugin_api import PluginContext
from aegis.plugins import Plugin
from aegis.version import runtime_version


PLUGIN_DATA_DIR = ROOT / "state" / "plugins"
USER_ROOT = ROOT
MODULE_PREFIX = "aegis_plugin_"

# SystemExit is included: a plugin calling sys.exit() must not quit AEGIS.
PLUGIN_ERRORS = (Exception, SystemExit)


@dataclass
class PluginSession:
    """A plugin's live screen object, or the reason it is unavailable."""

    plugin: Plugin
    screen: Any = None
    error: str = ""

    @property
    def ok(self) -> bool:
        return self.screen is not None and not self.error


def build_context(plugin: Plugin) -> PluginContext:
    plugin_dir = plugin.path or ROOT / "plugins" / plugin.plugin_id
    return PluginContext(
        plugin_id=plugin.plugin_id,
        plugin_dir=plugin_dir,
        data_dir=PLUGIN_DATA_DIR / plugin.plugin_id,
        root=ROOT,
        runtime_version=runtime_version(),
        user_root=USER_ROOT,
    )


def _import_factory(plugin: Plugin) -> Callable[[PluginContext], Any]:
    file_part, _, factory_name = plugin.entry.partition(":")
    plugin_dir = (plugin.path or ROOT / "plugins" / plugin.plugin_id).resolve()
    module_path = (plugin_dir / file_part).resolve()
    if plugin_dir not in module_path.parents:
        raise ImportError("entry is outside the plugin directory")
    if not module_path.is_file():
        raise ImportError(f"entry file not found: {file_part}")

    module_name = MODULE_PREFIX + plugin.plugin_id.replace("-", "_")
    spec = importlib.util.spec_from_file_location(module_name, module_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {file_part}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(module_name, None)
        raise

    factory = getattr(module, factory_name, None)
    if not callable(factory):
        raise ImportError(f"factory not found: {factory_name}")
    return factory


class PluginHost:
    """Owns plugin sessions for one Runtime run."""

    def __init__(self) -> None:
        self._sessions: dict[str, PluginSession] = {}

    def open(self, plugin: Plugin) -> PluginSession:
        existing = self._sessions.get(plugin.plugin_id)
        if existing:
            return existing

        session = PluginSession(plugin=plugin)
        if plugin.is_disabled:
            session.error = "This plugin is disabled."
        elif not plugin.entry:
            session.error = "This plugin provides no screen."
        else:
            try:
                session.screen = _import_factory(plugin)(build_context(plugin))
                if not callable(getattr(session.screen, "render", None)):
                    raise TypeError("plugin screen has no render()")
            except PLUGIN_ERRORS as exc:
                self._fail(session, "load", exc)
        self._sessions[plugin.plugin_id] = session
        return session

    def call(self, session: PluginSession, method: str, *args: Any, default: Any = None) -> Any:
        """Call an optional plugin method; failures mark the session failed."""
        if not session.ok:
            return default
        func = getattr(session.screen, method, None)
        if not callable(func):
            return default
        try:
            return func(*args)
        except PLUGIN_ERRORS as exc:
            self._fail(session, method, exc)
            return default

    def item_count(self, session: PluginSession) -> int:
        value = self.call(session, "item_count", default=0)
        try:
            return max(int(value or 0), 0)
        except (TypeError, ValueError):
            return 0

    def reset(self) -> None:
        self._sessions.clear()

    @staticmethod
    def _fail(session: PluginSession, stage: str, exc: BaseException) -> None:
        session.error = friendly_error(exc)
        session.screen = None
        log_exception(f"plugin {session.plugin.plugin_id} failed during {stage}", exc)
