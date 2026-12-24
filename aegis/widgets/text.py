"""Plain text helpers sized for the PiTFT console (about 53 columns)."""

PITFT_TEXT_WIDTH = 46


def wrap_text(text: str, width: int = PITFT_TEXT_WIDTH) -> str:
    """Word-wrap ``text`` to ``width`` columns, keeping existing line breaks."""
    wrapped: list[str] = []
    for paragraph in text.splitlines() or [""]:
        line = ""
        for word in paragraph.split():
            if line and len(line) + 1 + len(word) > width:
                wrapped.append(line)
                line = word
            else:
                line = f"{line} {word}".strip()
        wrapped.append(line)
    return "\n".join(wrapped)


def clip_text(text: str, width: int) -> str:
    """Shorten ``text`` to ``width`` columns with an ellipsis."""
    return text if len(text) <= width else text[: width - 1] + "…"
