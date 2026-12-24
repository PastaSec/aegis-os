from aegis.widgets.listbox import render_listbox, visible_window


def test_short_list_shows_everything_without_position_line():
    out = render_listbox(["a", "b", "c"], 1)
    assert out.splitlines() == ["  a", "> b", "  c"]


def test_window_follows_selection_to_last_item():
    items = [f"item{i}" for i in range(10)]
    out = render_listbox(items, 9)
    assert "> item9" in out
    assert "10/10" in out
    assert "item0" not in out


def test_window_never_runs_past_ends():
    assert visible_window(10, 0, 8) == (0, 8)
    assert visible_window(10, 9, 8) == (2, 10)
    assert visible_window(10, 5, 8) == (1, 9)
    assert visible_window(3, 2, 8) == (0, 3)


def test_every_home_item_is_visible_when_selected():
    from aegis.dashboard import HOME_ITEMS

    for index, item in enumerate(HOME_ITEMS):
        assert f"> {item}" in render_listbox(HOME_ITEMS, index)


def test_empty_list_uses_theme_message():
    assert "None found" in render_listbox([], 0)
