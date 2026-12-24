from aegis.widgets.markdown import escape_markup
from aegis.widgets.text import PITFT_TEXT_WIDTH, wrap_text


EDITOR_HEIGHT = 9
CURSOR = "_"


def render_editor(text: str, height: int = EDITOR_HEIGHT, width: int = PITFT_TEXT_WIDTH) -> str:
    """Show the tail of ``text`` wrapped to the PiTFT, with an end cursor."""
    lines = wrap_text(text, width).split("\n") if text else [""]
    if text.endswith("\n"):
        lines.append("")
    visible = lines[-height:]
    visible[-1] = visible[-1] + CURSOR
    return escape_markup("\n".join(visible))


def render_field(label: str, value: str) -> str:
    return escape_markup(f"{label}:\n\n> {value}{CURSOR}")
