from aegis.widgets.markdown import escape_markup


def render_searchbox(query: str) -> str:
    return f"/ {escape_markup(query)}_"
