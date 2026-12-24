import asyncio
from datetime import date, datetime

from aegis import inventory, journal
from aegis.dashboard import HOME_ITEMS, AegisDashboard
from aegis.models.text_input import InputOutcome, TextInput


# ---------- text input model ----------

def test_single_line_input_submits_on_enter_and_cancels_on_escape():
    field = TextInput()
    for ch in "12 gal":
        field.handle_key(ch if ch != " " else "space", ch)
    assert field.text == "12 gal"
    assert field.handle_key("enter", None) == InputOutcome.SUBMIT
    assert field.handle_key("escape", None) == InputOutcome.CANCEL


def test_multiline_input_adds_lines_and_saves_on_escape():
    note = TextInput(multiline=True)
    note.handle_key("a", "a")
    assert note.handle_key("enter", None) == InputOutcome.NONE
    note.handle_key("b", "b")
    note.handle_key("backspace", None)
    assert note.text == "a\n"
    assert note.handle_key("escape", None) == InputOutcome.SUBMIT
    note.handle_key("ctrl+u", None)
    assert note.text == ""


def test_input_respects_max_length_and_ignores_control_keys():
    field = TextInput(max_length=3)
    for key in ("a", "b", "c", "d"):
        field.handle_key(key, key)
    field.handle_key("f1", None)
    assert field.text == "abc"


# ---------- journal service ----------

def test_create_entry_writes_timestamped_markdown():
    when = datetime(2026, 12, 24, 9, 30, 5)
    path = journal.create_entry("daily", "Power out at 0915\nGenerator started", now=when)
    assert path.name == "2026-12-24-093005.md"
    text = path.read_text(encoding="utf-8")
    assert text.startswith("# Power out at 0915\n")
    assert "Time: 2026-12-24 09:30:05" in text
    assert journal.title_from_entry(path) == "Power out at 0915"
    assert journal.entries("daily")[0] == path, "newest entry first"


def test_entries_in_same_second_do_not_overwrite():
    when = datetime(2026, 12, 24, 9, 30, 5)
    first = journal.create_entry("ops", "one", now=when)
    second = journal.create_entry("ops", "two", now=when)
    assert first != second and second.exists()


# ---------- inventory service ----------

def test_read_and_set_fields_preserves_notes():
    path = inventory.INVENTORY / "water" / "drinking-water.md"
    assert inventory.read_fields(path)["Quantity"] == "Unknown"
    inventory.set_field(path, "Quantity", "14 gallons")
    inventory.set_field(path, "Expires", "2027-06-01")
    fields = inventory.read_fields(path)
    assert fields["Quantity"] == "14 gallons"
    assert fields["Expires"] == "2027-06-01"
    assert "one gallon per person per day" in path.read_text(encoding="utf-8")


def test_create_item_uses_template_and_unique_slug():
    first = inventory.create_item("medical", "Gauze Pads")
    second = inventory.create_item("medical", "Gauze Pads")
    assert first.name == "gauze-pads.md" and second.name == "gauze-pads-2.md"
    assert set(inventory.read_fields(first)) == set(inventory.FIELD_NAMES)


def test_expiry_state():
    today = date(2026, 12, 24)
    assert inventory.expiry_state("2026-12-01", today) == "expired"
    assert inventory.expiry_state("2027-01-10", today) == "soon"
    assert inventory.expiry_state("2028-01", today) == ""
    assert inventory.expiry_state("someday", today) == ""


# ---------- headless operator flows ----------

async def _type(pilot, text: str) -> None:
    for ch in text:
        await pilot.press({" ": "space", "\n": "enter"}.get(ch, ch))


async def _write_journal_entry() -> str:
    app = AegisDashboard()
    async with app.run_test() as pilot:
        app.selected = HOME_ITEMS.index("Field Journal")
        await pilot.press("enter")          # Journal
        await pilot.press("enter")          # + New Entry (daily)
        await _type(pilot, "quiet night\nradio check ok")
        await pilot.press("escape")         # save
        return app.view


def test_operator_writes_journal_entry_with_q_and_r_in_text():
    view = asyncio.run(_write_journal_entry())
    assert view == "journal"
    newest = journal.entries("daily")[0]
    text = newest.read_text(encoding="utf-8")
    assert text.startswith("# quiet night") and "radio check ok" in text


async def _edit_quantity() -> None:
    app = AegisDashboard()
    async with app.run_test() as pilot:
        app.selected = HOME_ITEMS.index("Inventory")
        await pilot.press("enter")
        app.selected = app.inventory_categories.index("water")
        await pilot.press("enter")
        await pilot.press("down", "enter")   # first item
        await pilot.press("enter")           # Quantity field
        await pilot.press("ctrl+u")
        await _type(pilot, "20 gal")
        await pilot.press("enter")


def test_operator_edits_inventory_quantity():
    asyncio.run(_edit_quantity())
    path = inventory.INVENTORY / "water" / "drinking-water.md"
    assert inventory.read_fields(path)["Quantity"] == "20 gal"


async def _search_with_bracket() -> str:
    app = AegisDashboard()
    async with app.run_test() as pilot:
        await pilot.press("slash", "left_square_bracket", "slash")
        return app.search_query


def test_search_text_with_markup_characters_does_not_crash():
    assert asyncio.run(_search_with_bracket()) == "[/"
