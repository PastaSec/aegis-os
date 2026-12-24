"""Building blocks for plugin screens: a page stack with menus, lists, text, and forms.

A plugin returns a ``PageStack`` from its factory. Pages push other pages on
Enter; Esc pops back inside the plugin, and from the first page returns to the
Runtime. Forms own the keyboard while open. Everything renders as plain text
sized for the PiTFT.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Sequence

from aegis.models.text_input import InputOutcome, TextInput
from aegis.widgets.editor import render_editor, render_field
from aegis.widgets.listbox import render_listbox
from aegis.widgets.markdown import escape_markup
from aegis.widgets.text import wrap_text


LIST_FOOTER = "↑↓ Select  Enter Open  Esc Back  Q Quit"
TEXT_FOOTER = "↑↓ Scroll  Esc Back  Q Quit"
FORM_FOOTER = "Type  Enter Next  Esc Cancel  Ctrl+U Clear"
NOTE_FOOTER = "Type  Enter New line  Esc Done  Ctrl+U Clear"
TEXT_PAGE_HEIGHT = 11


class Page:
    """Base page. Subclasses override what they need."""

    title: str = ""
    footer: str = LIST_FOOTER
    owns_keyboard: bool = False

    def status(self) -> str:
        return self.title

    def render(self, selected: int) -> str:
        return ""

    def item_count(self) -> int:
        return 0

    def select(self, index: int) -> "Page | None":
        return None

    def handle_key(self, key: str, character: str | None) -> "str | None":
        """Return "pop" to close this page, "handled" to consume, None to ignore."""
        return None

    def on_resume(self) -> None:
        """Called when a page above this one closes (refresh data here)."""


@dataclass
class MenuItem:
    label: str
    open: Callable[[], Page | None]


class MenuPage(Page):
    def __init__(self, title: str, items: Sequence[MenuItem], intro: str = "") -> None:
        self.title = title
        self.items = list(items)
        self.intro = intro

    def render(self, selected: int) -> str:
        body = render_listbox([escape_markup(item.label) for item in self.items], selected)
        return f"{escape_markup(wrap_text(self.intro))}\n\n{body}" if self.intro else body

    def item_count(self) -> int:
        return len(self.items)

    def select(self, index: int) -> Page | None:
        return self.items[index].open() if 0 <= index < len(self.items) else None


class ListPage(Page):
    """A list whose rows are rebuilt from ``load()`` each time it is shown."""

    def __init__(self, title: str, load: Callable[[], list[tuple[str, Callable[[], Page | None]]]],
                 empty: str = "Nothing here yet.") -> None:
        self.title = title
        self.load = load
        self.empty = empty
        self.rows = load()

    def status(self) -> str:
        return f"{self.title}: {len(self.rows)}"

    def on_resume(self) -> None:
        self.rows = self.load()

    def render(self, selected: int) -> str:
        if not self.rows:
            return wrap_text(self.empty)
        return render_listbox([escape_markup(label) for label, _ in self.rows], selected)

    def item_count(self) -> int:
        return len(self.rows)

    def select(self, index: int) -> Page | None:
        return self.rows[index][1]() if 0 <= index < len(self.rows) else None


class TextPage(Page):
    """Read-only wrapped text. Up/Down scroll by moving the selection."""

    footer = TEXT_FOOTER

    def __init__(self, title: str, text: str, status: str = "") -> None:
        self.title = title
        self._status = status or title
        self.lines = wrap_text(text).split("\n")

    def status(self) -> str:
        return self._status

    def item_count(self) -> int:
        return max(len(self.lines) - TEXT_PAGE_HEIGHT + 1, 1)

    def render(self, selected: int) -> str:
        visible = self.lines[selected : selected + TEXT_PAGE_HEIGHT]
        return escape_markup("\n".join(visible))


@dataclass
class FormField:
    name: str
    label: str
    value: str = ""
    multiline: bool = False
    required: bool = False
    hint: str = ""


class FormPage(Page):
    """Asks for each field in turn. Enter moves on; the last field submits."""

    owns_keyboard = True

    def __init__(self, title: str, fields: list[FormField],
                 on_submit: Callable[[dict[str, str]], "Page | None"]) -> None:
        self.title = title
        self.fields = fields
        self.on_submit = on_submit
        self.index = 0
        self.result_page: Page | None = None
        self.input = TextInput()
        self._load_field()

    @property
    def current(self) -> FormField:
        return self.fields[self.index]

    @property
    def footer(self) -> str:  # type: ignore[override]
        return NOTE_FOOTER if self.current.multiline else FORM_FOOTER

    def _load_field(self) -> None:
        self.input = TextInput(text=self.current.value, multiline=self.current.multiline)

    def status(self) -> str:
        return f"{self.title} {self.index + 1}/{len(self.fields)}"

    def render(self, selected: int) -> str:
        if self.current.multiline:
            body = escape_markup(f"{self.current.label}:") + "\n\n" + render_editor(self.input.text, height=7)
        else:
            body = render_field(self.current.label, self.input.text)
        if self.current.hint:
            body += "\n\n" + escape_markup(wrap_text(self.current.hint))
        return body

    def handle_key(self, key: str, character: str | None) -> str | None:
        multiline_done = self.current.multiline and key == "escape"
        outcome = self.input.handle_key(key, character)
        if outcome == InputOutcome.CANCEL:
            return "pop"
        if outcome == InputOutcome.SUBMIT or multiline_done:
            if self.current.required and not self.input.value:
                return "handled"
            self.current.value = self.input.value
            if self.index + 1 < len(self.fields):
                self.index += 1
                self._load_field()
                return "handled"
            result = self.on_submit({f.name: f.value for f in self.fields})
            self.result_page = result if isinstance(result, Page) else None
            return "pop"
        return "handled"


RowList = list[tuple[str, Callable[[], "Page | None"]]]


class JobPage(Page):
    """Shows a background ``aegis.jobs.Job``: progress while it runs, then the result.

    The result is shown as scrollable text, or as a list when ``rows`` turns it
    into openable rows. ``summary`` turns a non-text result into text. With a
    ``saver``, S saves the result text (for example to the Field Journal). Esc
    while running cancels the job.
    """

    def __init__(self, title: str, job, summary: Callable[[object], str] | None = None,
                 rows: Callable[[object], RowList] | None = None,
                 saver: Callable[[str, str], str] | None = None) -> None:
        self.title = title
        self.job = job
        self.summary = summary
        self.rows_for = rows
        self.saver = saver
        self.notice = ""
        self._text: str | None = None
        self._rows: RowList | None = None

    @property
    def live(self) -> bool:
        return self.job.running

    @property
    def footer(self) -> str:  # type: ignore[override]
        if self.job.running:
            return "Working...  Esc Cancel  Q Quit"
        save = "  S Save" if self.saver else ""
        return ("↑↓ Select  Enter Open" if self.rows() else "↑↓ Scroll") + save + "  Esc Back"

    def status(self) -> str:
        if self.job.running:
            return f"{self.title} {self.job.elapsed}s"
        return f"{self.title}: {self.notice}" if self.notice else self.title

    def text(self) -> str:
        if self._text is None and not self.job.running:
            result = self.job.result
            if self.job.error:
                self._text = self.job.error
            elif isinstance(result, str):
                self._text = result
            elif self.summary is not None:
                self._text = self.summary(result)
            else:
                self._text = str(result)
        return self._text or ""

    def rows(self) -> RowList:
        if self.job.running or self.rows_for is None or self.job.error or isinstance(self.job.result, str):
            return []
        if self._rows is None:
            self._rows = self.rows_for(self.job.result)
        return self._rows

    def lines(self) -> list[str]:
        return wrap_text(self.text()).split("\n")

    def render(self, selected: int) -> str:
        if self.job.running:
            return escape_markup(wrap_text(f"{self.job.label}...\n\n{self.job.elapsed} s elapsed.\n\nEsc cancels."))
        rows = self.rows()
        if rows:
            header = escape_markup(wrap_text(self.text())) if self.text() else ""
            body = render_listbox([escape_markup(label) for label, _ in rows], selected)
            return f"{header}\n\n{body}" if header else body
        visible = self.lines()[selected : selected + TEXT_PAGE_HEIGHT]
        return escape_markup("\n".join(visible))

    def item_count(self) -> int:
        if self.job.running:
            return 0
        rows = self.rows()
        return len(rows) if rows else max(len(self.lines()) - TEXT_PAGE_HEIGHT + 1, 1)

    def select(self, index: int) -> Page | None:
        rows = self.rows()
        return rows[index][1]() if 0 <= index < len(rows) else None

    def handle_key(self, key: str, character: str | None) -> str | None:
        if key == "escape" and self.job.running:
            self.job.cancel()
            return "pop"
        if character in ("s", "S") and self.saver and not self.job.running:
            text = self.text()
            if self.rows():
                text += "\n\n" + "\n".join(label for label, _ in self.rows())
            self.notice = self.saver(self.title, text)
            return "handled"
        return None


class PageStack:
    """The PluginScreen a kit-based plugin returns. Tracks selection per page."""

    def __init__(self, root: Page) -> None:
        self.pages: list[Page] = [root]
        self.selections: list[int] = [0]
        self._pending_selection: int | None = None

    @property
    def top(self) -> Page:
        return self.pages[-1]

    def render(self, selected: int) -> str:
        self.selections[-1] = selected
        return self.top.render(selected)

    def status(self) -> str:
        return escape_markup(self.top.status())

    def footer(self) -> str:
        return self.top.footer

    def item_count(self) -> int:
        return 0 if self.top.owns_keyboard else self.top.item_count()

    def refresh(self) -> None:
        self.top.on_resume()

    def is_live(self) -> bool:
        """True while the top page shows changing work (the Runtime redraws it)."""
        return bool(getattr(self.top, "live", False))

    def select(self, index: int) -> None:
        if self.top.owns_keyboard:
            return
        self.selections[-1] = index
        page = self.top.select(index)
        if page is not None:
            self.push(page)

    def push(self, page: Page) -> None:
        self.pages.append(page)
        self.selections.append(0)
        self._pending_selection = 0

    def pop(self) -> None:
        self.pages.pop()
        self.selections.pop()
        self.top.on_resume()
        count = self.top.item_count()
        self._pending_selection = min(self.selections[-1], max(count - 1, 0))

    def handle_key(self, key: str, character: str | None) -> bool:
        result = self.top.handle_key(key, character)
        if result == "pop":
            follow_up = getattr(self.top, "result_page", None)
            self.pop()
            if isinstance(follow_up, Page):
                self.push(follow_up)
            return True
        if result == "handled" or self.top.owns_keyboard:
            return True
        if key == "escape" and len(self.pages) > 1:
            self.pop()
            return True
        return False

    def selection(self) -> int | None:
        """Selection the Runtime should adopt after the last action, if any."""
        value, self._pending_selection = self._pending_selection, None
        return value
