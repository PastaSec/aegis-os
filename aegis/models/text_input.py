"""Keyboard text entry for field forms.

Deliberately simple: typing appends at the end, Backspace deletes the last
character, Ctrl+U clears. No cursor movement - this is a field notebook, not
a word processor.

Single-line fields: Enter saves, Esc cancels.
Multi-line notes: Enter adds a line, Esc saves and returns.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


DEFAULT_MAX_LENGTH = 4000


class InputOutcome(str, Enum):
    NONE = "none"
    SUBMIT = "submit"
    CANCEL = "cancel"


@dataclass
class TextInput:
    text: str = ""
    multiline: bool = False
    max_length: int = DEFAULT_MAX_LENGTH

    def handle_key(self, key: str, character: str | None) -> InputOutcome:
        if key == "escape":
            return InputOutcome.SUBMIT if self.multiline else InputOutcome.CANCEL
        if key == "enter":
            if not self.multiline:
                return InputOutcome.SUBMIT
            self._append("\n")
        elif key == "backspace":
            self.text = self.text[:-1]
        elif key == "ctrl+u":
            self.text = ""
        elif key == "tab":
            self._append("  ")
        elif character and len(character) == 1 and character.isprintable():
            self._append(character)
        return InputOutcome.NONE

    def _append(self, value: str) -> None:
        if len(self.text) + len(value) <= self.max_length:
            self.text += value

    @property
    def value(self) -> str:
        return self.text.strip()
