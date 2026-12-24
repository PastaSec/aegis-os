"""Inventory service: plain Markdown files under inventory/<category>/.

An item file starts with a title and ``Key: value`` lines, then free notes:

    # Drinking Water

    Quantity: 12 gallons
    Location: Garage
    Status: OK
    Expires: 2027-06-01

    ## Notes
"""
from __future__ import annotations

import re
from datetime import date
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
INVENTORY = ROOT / "inventory"

FIELD_NAMES = ("Quantity", "Location", "Status", "Expires")
EXPIRY_SOON_DAYS = 30
FIELD_LINE = re.compile(r"^([A-Za-z][A-Za-z ]{0,20}):\s*(.*)$")


def categories() -> list[str]:
    if not INVENTORY.exists():
        return []
    return sorted([d.name for d in INVENTORY.iterdir() if d.is_dir()])


def items(category: str) -> list[Path]:
    folder = INVENTORY / category
    if not folder.exists():
        return []
    return sorted(folder.glob("*.md"))


def title_from_item(path: Path) -> str:
    return path.stem.replace("-", " ").replace("_", " ").title()


def read_item(path: Path) -> str:
    try:
        return path.read_text(errors="replace")
    except Exception as exc:
        return f"# Error\n\nCould not read inventory item:\n\n{exc}"


def _header_lines(lines: list[str]) -> range:
    """Indexes of the field area: after the title, before the first section."""
    end = next((i for i, line in enumerate(lines) if line.startswith("## ")), len(lines))
    return range(0, end)


def read_fields(path: Path) -> dict[str, str]:
    lines = read_item(path).splitlines()
    fields: dict[str, str] = {}
    for index in _header_lines(lines):
        match = FIELD_LINE.match(lines[index])
        if match and not lines[index].startswith("#"):
            fields[match.group(1).strip().title()] = match.group(2).strip()
    return fields


def set_field(path: Path, name: str, value: str) -> None:
    """Set ``name: value`` in the item's field area, preserving everything else."""
    lines = read_item(path).splitlines()
    new_line = f"{name}: {value.strip()}"
    last_field = None
    for index in _header_lines(lines):
        match = FIELD_LINE.match(lines[index])
        if match and not lines[index].startswith("#"):
            last_field = index
            if match.group(1).strip().lower() == name.lower():
                lines[index] = new_line
                break
    else:
        if last_field is not None:
            lines.insert(last_field + 1, new_line)
        else:
            insert_at = 1 if lines and lines[0].startswith("# ") else 0
            lines[insert_at:insert_at] = ["", new_line]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or "item"


def create_item(category: str, name: str) -> Path:
    folder = INVENTORY / category
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{slugify(name)}.md"
    counter = 2
    while path.exists():
        path = folder / f"{slugify(name)}-{counter}.md"
        counter += 1
    fields = "\n".join(f"{field}: " for field in FIELD_NAMES)
    path.write_text(f"# {name.strip()}\n\n{fields}\n\n## Notes\n", encoding="utf-8")
    return path


def parse_expiry(value: str) -> date | None:
    """Parse ``YYYY-MM-DD`` or ``YYYY-MM`` (end of month treated as first day)."""
    value = value.strip()
    for pattern in (r"^(\d{4})-(\d{2})-(\d{2})$", r"^(\d{4})-(\d{2})$"):
        match = re.match(pattern, value)
        if match:
            parts = [int(part) for part in match.groups()] + [1]
            try:
                return date(parts[0], parts[1], parts[2])
            except ValueError:
                return None
    return None


def expiry_state(value: str, today: date | None = None) -> str:
    """Return "expired", "soon", or "" for an Expires field value."""
    expires = parse_expiry(value or "")
    if not expires:
        return ""
    days = (expires - (today or date.today())).days
    if days < 0:
        return "expired"
    if days <= EXPIRY_SOON_DAYS:
        return "soon"
    return ""
