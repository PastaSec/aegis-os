from pathlib import Path

from aegis.journal import entries as journal_entries
from aegis.journal import read_entry, title_from_entry
from aegis.widgets.editor import render_editor
from aegis.widgets.frame import render_frame
from aegis.widgets.listbox import render_listbox
from aegis.widgets.markdown import escape_markup, render_markdown_preview
from aegis.widgets.text import clip_text


NEW_ENTRY_LABEL = "+ New Entry"
ENTRY_TITLE_WIDTH = 44
EDITOR_FOOTER = "Type  Enter New line  Esc Save  Ctrl+U Clear"


def render_journal_screen(categories: list[str], selected: int) -> str:
    items = [NEW_ENTRY_LABEL] + [category.title() for category in categories]
    return render_frame("Field Journal", f"Categories: {len(categories)}", render_listbox(items, selected))


def render_journal_category_screen(category: str, selected: int) -> str:
    entries = journal_entries(category)
    titles = [escape_markup(clip_text(title_from_entry(entry), ENTRY_TITLE_WIDTH)) for entry in entries]
    items = [NEW_ENTRY_LABEL] + titles
    return render_frame(category.title(), f"Entries: {len(entries)}", render_listbox(items, selected))


def render_journal_entry_screen(entry: Path) -> str:
    title = title_from_entry(entry)
    preview = render_markdown_preview(read_entry(entry))
    return render_frame(escape_markup(clip_text(title, ENTRY_TITLE_WIDTH)), "Field Journal", preview)


def render_journal_editor_screen(category: str, text: str) -> str:
    return render_frame("New Entry", f"Journal / {category.title()}", render_editor(text), EDITOR_FOOTER)
