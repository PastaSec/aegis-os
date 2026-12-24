from pathlib import Path

import pytest

from aegis.plugin_host import PluginHost
from aegis.plugins import discover_plugins, entry_error, validate_plugin_manifest


GOOD_SCREEN = '''
class Screen:
    def __init__(self, ctx):
        self.ctx = ctx
        self.refreshed = 0
    def render(self, selected):
        return f"hello {self.ctx.plugin_id} {selected}"
    def item_count(self):
        return 3
    def refresh(self):
        self.refreshed += 1

def create_screen(ctx):
    return Screen(ctx)
'''


def make_plugin(root: Path, plugin_id: str, code: str | None = None, **fields: str) -> Path:
    folder = root / plugin_id
    folder.mkdir(parents=True)
    manifest = {"id": plugin_id, "name": plugin_id.title(), "version": "1.0", **fields}
    if code is not None:
        manifest.setdefault("entry", "plugin.py:create_screen")
        (folder / "plugin.py").write_text(code, encoding="utf-8")
    (folder / "plugin.yaml").write_text(
        "\n".join(f"{key}: {value}" for key, value in manifest.items()), encoding="utf-8"
    )
    return folder


@pytest.mark.parametrize(
    "entry, ok",
    [
        ("plugin.py:create_screen", True),
        ("sub/screen.py:build", True),
        ("plugin.py", False),
        ("plugin.txt:create", False),
        ("../evil.py:create", False),
        ("/abs/evil.py:create", False),
        ("plugin.py:not-an-identifier", False),
    ],
)
def test_entry_validation(entry, ok):
    assert (entry_error(entry) == "") is ok


def test_manifest_with_bad_entry_is_invalid():
    errors = validate_plugin_manifest({"id": "x", "name": "X", "version": "1", "entry": "../x.py:y"})
    assert errors


def test_good_plugin_opens_and_renders(tmp_path):
    make_plugin(tmp_path, "good", GOOD_SCREEN)
    (plugin,) = discover_plugins(tmp_path)
    host = PluginHost()
    session = host.open(plugin)
    assert session.ok
    assert host.call(session, "render", 2) == "hello good 2"
    assert host.item_count(session) == 3
    host.call(session, "refresh")
    assert session.screen.refreshed == 1
    assert host.open(plugin) is session, "sessions are reused for the run"


@pytest.mark.parametrize(
    "code",
    [
        "raise RuntimeError('boom at import')",
        "def create_screen(ctx):\n    raise ValueError('factory broke')",
        "x = 1",  # factory missing
        "def create_screen(ctx):\n    return object()",  # no render()
        "def create_screen(ctx)\n    pass",  # syntax error
        "import sys\nsys.exit(3)",  # must not quit AEGIS
    ],
)
def test_broken_plugins_never_raise(tmp_path, code):
    make_plugin(tmp_path, "broken", code)
    (plugin,) = discover_plugins(tmp_path)
    session = PluginHost().open(plugin)
    assert not session.ok
    assert session.error
    assert "Traceback" not in session.error


def test_render_failure_marks_session_failed(tmp_path):
    code = "class S:\n    def render(self, s):\n        raise KeyError('x')\ndef create_screen(ctx):\n    return S()"
    make_plugin(tmp_path, "flaky", code)
    (plugin,) = discover_plugins(tmp_path)
    host = PluginHost()
    session = host.open(plugin)
    assert host.call(session, "render", 0, default="fallback") == "fallback"
    assert not session.ok and "KeyError" in session.error


def test_disabled_plugin_is_never_imported(tmp_path):
    make_plugin(tmp_path, "sleeper", "raise SystemExit('must not run')", status="disabled")
    (plugin,) = discover_plugins(tmp_path)
    session = PluginHost().open(plugin)
    assert not session.ok and "disabled" in session.error


def test_metadata_only_plugin_has_no_screen(tmp_path):
    make_plugin(tmp_path, "info")
    (plugin,) = discover_plugins(tmp_path)
    assert not plugin.has_screen
    assert "no screen" in PluginHost().open(plugin).error


def test_missing_entry_file_is_reported(tmp_path):
    make_plugin(tmp_path, "ghost", entry="missing.py:create_screen")
    (plugin,) = discover_plugins(tmp_path)
    session = PluginHost().open(plugin)
    assert "not found" in session.error


def test_duplicate_ids_register_once(tmp_path):
    make_plugin(tmp_path, "a-first", id="dup")
    make_plugin(tmp_path, "b-second", id="DUP")
    plugins = discover_plugins(tmp_path)
    assert [p.path.name for p in plugins] == ["a-first"]


def test_bundled_diagnostics_plugin_is_discovered():
    ids = [plugin.plugin_id for plugin in discover_plugins()]
    assert "diagnostics" in ids
