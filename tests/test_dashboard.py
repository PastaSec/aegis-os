"""Headless walk of the Runtime: every Home item opens and returns."""
import asyncio

from aegis.dashboard import HOME_ITEMS, AegisDashboard


def screen_text(app: AegisDashboard) -> str:
    return str(app.query_one("#screen").render())


async def _walk_home_items() -> list[str]:
    app = AegisDashboard()
    visited = []
    async with app.run_test() as pilot:
        for index, item in enumerate(HOME_ITEMS):
            app.selected = index
            await pilot.press("enter")
            visited.append(app.view)
            await pilot.press("escape")
            assert app.view == "home", f"Esc from {item} did not return home"
    return visited


def test_every_home_item_opens_and_returns():
    visited = asyncio.run(_walk_home_items())
    assert len(visited) == len(HOME_ITEMS)
    assert "plugin_list" in visited and "system" in visited


async def _open_diagnostics() -> tuple[str, str]:
    app = AegisDashboard()
    async with app.run_test() as pilot:
        app.selected = HOME_ITEMS.index("Plugins")
        await pilot.press("enter")
        app.selected = [p.plugin_id for p in app.plugins].index("diagnostics")
        await pilot.press("enter")
        view = app.view
        await pilot.press("down", "r")
        text = screen_text(app)
    return view, text


def test_diagnostics_opens_from_plugins_menu():
    view, text = asyncio.run(_open_diagnostics())
    assert view == "plugin"
    assert "Diagnostics" in text and "Plugin Unavailable" not in text


async def _search(keys: list[str]) -> AegisDashboard:
    app = AegisDashboard()
    async with app.run_test() as pilot:
        await pilot.press("slash", *keys)
    return app


def test_enter_shows_results_instead_of_opening_first_document():
    app = asyncio.run(_search(list("water") + ["enter"]))
    assert app.view == "search_results"
    assert app.search_results
    assert app.item_count() == len(app.search_results), "results are not capped at 8"


def test_typing_q_or_r_in_search_does_not_trigger_shortcuts():
    app = asyncio.run(_search(list("quarry")))
    assert app.search_query == "quarry"
    assert app.view == "search_input"
    assert app.return_code is None, "typing q must not quit AEGIS"
