import asyncio

from aegis.dashboard import AegisDashboard
from aegis.plugin_host import PluginHost
from aegis.plugins import discover_plugins


def test_plugins_declare_search_hooks():
    hooks = {p.plugin_id for p in discover_plugins() if p.search}
    assert {"communications", "navigation"} <= hooks


def test_plugin_search_finds_contacts_and_waypoints(isolated_user_root):
    import sys

    from aegis import geo

    host = PluginHost()
    plugins = discover_plugins()
    results = host.search(plugins, "poison")
    assert any(r.document_title == "Poison Control" for r in results)
    assert results[0].pack_name.startswith("Communications/")

    nav = sys.modules.get("aegis_plugin_navigation")
    if nav is None:
        host.open(next(p for p in plugins if p.plugin_id == "navigation"))
        nav = sys.modules["aegis_plugin_navigation"]
    nav.add_waypoint(isolated_user_root / "nav", "Water Cache", geo.LatLon(27.0, -82.0))
    assert any(r.document_title == "Water Cache" for r in host.search(plugins, "cache"))


def test_failing_plugin_search_is_skipped(tmp_path):
    folder = tmp_path / "bad"
    folder.mkdir()
    (folder / "plugin.yaml").write_text("id: bad\nname: Bad\nversion: 1\nsearch: plugin.py:search\n", encoding="utf-8")
    (folder / "plugin.py").write_text("def search(ctx, q):\n    raise RuntimeError('x')\n", encoding="utf-8")
    assert PluginHost().search(discover_plugins(tmp_path), "x") == []


async def _search(query: str) -> list[str]:
    app = AegisDashboard()
    async with app.run_test() as pilot:
        await pilot.press("slash", *[{" ": "space"}.get(c, c) for c in query], "enter")
        return [r.pack_name for r in app.search_results]


def test_universal_search_includes_plugin_results():
    sources = asyncio.run(_search("poison"))
    assert any(s.startswith("Communications/") for s in sources)


def test_filtered_search_stays_knowledge_only():
    sources = asyncio.run(_search("title: poison"))
    assert not any(s.startswith("Communications/") for s in sources)


def test_battery_check_and_hardware_rows():
    from aegis.monitor import get_system_state
    from aegis.screens.hardware import render_hardware_screen

    text = render_hardware_screen(get_system_state())
    assert "Battery" in text and "free" in text
