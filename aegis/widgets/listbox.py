from aegis.themes.field import FIELD_THEME, FieldTheme


DEFAULT_VISIBLE_ROWS = 8


def visible_window(count: int, selected: int, limit: int = DEFAULT_VISIBLE_ROWS) -> tuple[int, int]:
    """Return the ``[start, end)`` slice of a list that keeps ``selected`` visible.

    The window follows the selection, keeping it centered where possible, and
    never runs past either end of the list.
    """
    if limit <= 0 or count <= limit:
        return 0, count
    selected = min(max(selected, 0), count - 1)
    start = min(max(selected - limit // 2, 0), count - limit)
    return start, start + limit


def render_listbox(
    items: list[str],
    selected: int,
    limit: int = DEFAULT_VISIBLE_ROWS,
    *,
    theme: FieldTheme = FIELD_THEME,
) -> str:
    if not items:
        return theme.empty_menu

    start, end = visible_window(len(items), selected, limit)
    lines = []
    for index in range(start, end):
        pointer = theme.selection(index == selected)
        lines.append(f"{pointer} {items[index]}")
    if end - start < len(items):
        position = min(max(selected, 0), len(items) - 1) + 1
        lines.append(theme.muted_text(f"  {position}/{len(items)}"))
    return "\n".join(lines)
