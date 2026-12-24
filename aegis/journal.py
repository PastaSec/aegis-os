"""Field Journal service: plain Markdown files under journal/<category>/."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
JOURNAL = ROOT / "journal"
DEFAULT_CATEGORY = "daily"
TITLE_LENGTH = 40
FILENAME_FORMAT = "%Y-%m-%d-%H%M%S"


def categories() -> list[str]:
    if not JOURNAL.exists():
        return []
    return sorted([d.name for d in JOURNAL.iterdir() if d.is_dir()])


def entries(category: str) -> list[Path]:
    folder = JOURNAL / category
    if not folder.exists():
        return []
    return sorted(folder.glob("*.md"), key=lambda path: path.stem, reverse=True)


def _first_heading(path: Path) -> str:
    try:
        with path.open(encoding="utf-8", errors="replace") as handle:
            for _ in range(5):
                line = handle.readline()
                if line.startswith("# "):
                    return line[2:].strip()
    except Exception:
        pass
    return ""


def title_from_entry(path: Path) -> str:
    """Entry title: its first heading, else a readable form of the file name."""
    return _first_heading(path) or path.stem.replace("-", " ").replace("_", " ").title()


def read_entry(path: Path) -> str:
    try:
        return path.read_text(errors="replace")
    except Exception as exc:
        return f"# Error\n\nCould not read journal entry:\n\n{exc}"


def _entry_title(text: str) -> str:
    for line in text.splitlines():
        line = line.strip().lstrip("#").strip()
        if line:
            return line if len(line) <= TITLE_LENGTH else line[: TITLE_LENGTH - 3] + "..."
    return "Field Entry"


def _unique_path(folder: Path, stem: str) -> Path:
    path = folder / f"{stem}.md"
    counter = 2
    while path.exists():
        path = folder / f"{stem}-{counter}.md"
        counter += 1
    return path


def create_entry(category: str, text: str, now: datetime | None = None) -> Path:
    """Save a new timestamped journal entry and return its path.

    The first line of ``text`` becomes the title. Files are named by local
    time so they sort newest-first.
    """
    now = now or datetime.now()
    folder = JOURNAL / (category or DEFAULT_CATEGORY)
    folder.mkdir(parents=True, exist_ok=True)
    path = _unique_path(folder, now.strftime(FILENAME_FORMAT))
    body = text.strip()
    content = (
        f"# {_entry_title(body)}\n\n"
        f"Time: {now.isoformat(sep=' ', timespec='seconds')}\n\n"
        f"{body}\n"
    )
    path.write_text(content, encoding="utf-8")
    return path
