from pathlib import Path

from aegis.inventory import FIELD_NAMES, expiry_state, read_fields, read_item, title_from_item
from aegis.inventory import items as inventory_items
from aegis.widgets.editor import render_field
from aegis.widgets.frame import render_frame
from aegis.widgets.listbox import render_listbox
from aegis.widgets.markdown import escape_markup, render_markdown_preview


NEW_ITEM_LABEL = "+ New Item"
ITEM_FOOTER = "↑↓ Select  Enter Edit  Esc Back  Q Quit"
FIELD_FOOTER = "Type  Enter Save  Esc Cancel  Ctrl+U Clear"
EXPIRY_MARKERS = {"expired": " [EXPIRED]", "soon": " [expires soon]"}
NOTES_PREVIEW_LINES = 6


def item_label(item: Path) -> str:
    state = expiry_state(read_fields(item).get("Expires", ""))
    marker = EXPIRY_MARKERS.get(state, "")
    return escape_markup(f"{title_from_item(item)}{marker}")


def render_inventory_screen(categories: list[str], selected: int) -> str:
    items = [category.title() for category in categories]
    return render_frame("Inventory", f"Categories: {len(items)}", render_listbox(items, selected))


def render_inventory_category_screen(category: str, selected: int) -> str:
    paths = inventory_items(category)
    names = [NEW_ITEM_LABEL] + [item_label(item) for item in paths]
    return render_frame(category.title(), f"Items: {len(paths)}", render_listbox(names, selected))


def _notes(item: Path) -> str:
    text = read_item(item)
    marker = text.find("\n## ")
    if marker < 0:
        return ""
    lines = render_markdown_preview(text[marker:]).strip("\n").splitlines()
    return "\n".join(lines[:NOTES_PREVIEW_LINES])


def render_inventory_item_screen(item: Path, selected: int = 0) -> str:
    fields = read_fields(item)
    rows = []
    for name in FIELD_NAMES:
        value = fields.get(name, "")
        if name == "Expires" and expiry_state(value):
            value += EXPIRY_MARKERS[expiry_state(value)]
        rows.append(escape_markup(f"{name + ':':<10}{value or '-'}"))
    body = render_listbox(rows, selected)
    notes = _notes(item)
    if notes:
        body += f"\n\n{notes}"
    return render_frame(escape_markup(title_from_item(item)), "Inventory", body, ITEM_FOOTER)


def render_inventory_field_screen(item: Path, field: str, value: str) -> str:
    hint = "\n\nFormat: YYYY-MM-DD" if field == "Expires" else ""
    return render_frame(escape_markup(title_from_item(item)), f"Edit {field}", render_field(field, value) + hint, FIELD_FOOTER)


def render_inventory_new_screen(category: str, value: str) -> str:
    return render_frame("New Item", f"Inventory / {category.title()}", render_field("Item name", value), FIELD_FOOTER)
