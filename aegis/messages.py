"""Message board and outgoing queue: plain Markdown files under comms/messages/.

Shared by the Communications capability (people write and read messages) and
radio plugins such as Meshtastic (send the queue, log what arrives). Each
message is one file with YAML front matter:

    ---
    type: message
    status: queued | sent | received | note
    subject: Road blocked
    from: ...
    to: ...
    time: 2026-12-24 09:30:05
    via: meshtastic        (optional)
    ---

    Tree down on Elm St.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import yaml

from aegis.knowledge import split_front_matter


MESSAGE_STATUSES = ("queued", "sent", "received", "note")
MESSAGE_TIME_FORMAT = "%Y-%m-%d-%H%M%S"


@dataclass
class Message:
    path: Path
    status: str
    subject: str
    sender: str
    recipient: str
    time: str
    body: str
    via: str = ""

    @property
    def label(self) -> str:
        return f"[{self.status.upper()}] {self.subject}"


def messages_dir(comms_folder: Path) -> Path:
    return comms_folder / "messages"


def _unique(folder: Path, now: datetime) -> Path:
    path = folder / f"{now.strftime(MESSAGE_TIME_FORMAT)}.md"
    counter = 2
    while path.exists():
        path = folder / f"{now.strftime(MESSAGE_TIME_FORMAT)}-{counter}.md"
        counter += 1
    return path


def save_message(comms_folder: Path, values: dict[str, str], status: str,
                 now: datetime | None = None, via: str = "") -> Path:
    now = now or datetime.now()
    folder = messages_dir(comms_folder)
    folder.mkdir(parents=True, exist_ok=True)
    path = _unique(folder, now)
    meta = {
        "type": "message",
        "status": status,
        "subject": values.get("subject", "").strip() or "(no subject)",
        "from": values.get("from", "").strip(),
        "to": values.get("to", "").strip(),
        "time": now.isoformat(sep=" ", timespec="seconds"),
    }
    if via:
        meta["via"] = via
    front = yaml.safe_dump(meta, sort_keys=False, allow_unicode=True)
    path.write_text(f"---\n{front}---\n\n{values.get('message', '').strip()}\n", encoding="utf-8")
    return path


def load_messages(comms_folder: Path) -> list[Message]:
    """Messages newest first. Unreadable files are skipped."""
    messages = []
    for path in sorted(messages_dir(comms_folder).glob("*.md"), key=lambda p: p.stem, reverse=True):
        try:
            meta, body = split_front_matter(path.read_text(encoding="utf-8", errors="replace"))
        except Exception:
            continue
        messages.append(Message(
            path=path,
            status=str(meta.get("status") or "note"),
            subject=str(meta.get("subject") or path.stem),
            sender=str(meta.get("from") or ""),
            recipient=str(meta.get("to") or ""),
            time=str(meta.get("time") or ""),
            body=body.strip(),
            via=str(meta.get("via") or ""),
        ))
    return messages


def queued_messages(comms_folder: Path) -> list[Message]:
    """Outgoing queue, oldest first (send in the order written)."""
    return [m for m in reversed(load_messages(comms_folder)) if m.status == "queued"]


def set_message_status(message: Message, status: str, via: str = "") -> None:
    meta, body = split_front_matter(message.path.read_text(encoding="utf-8"))
    meta["status"] = status
    if via:
        meta["via"] = via
    front = yaml.safe_dump(meta, sort_keys=False, allow_unicode=True)
    message.path.write_text(f"---\n{front}---\n\n{body.strip()}\n", encoding="utf-8")
    message.status = status
