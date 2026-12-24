"""AEGIS Communications capability.

Plain files under ``comms/``:

- ``comms/contacts.yaml``: emergency contacts.
- ``comms/frequencies.yaml``: optional local frequencies (merged with the
  reference list shipped in this plugin).
- ``comms/messages/*.md``: message board. Outgoing messages wait as
  ``queued`` until a radio plugin (or the operator) marks them sent.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import yaml

from aegis.knowledge import split_front_matter
from aegis.plugin_api import PluginContext
from aegis.plugin_kit import FormField, FormPage, ListPage, MenuItem, MenuPage, Page, PageStack, TextPage


CONTACT_FIELDS = ("name", "role", "phone", "radio", "notes")
CONTACTS_HEADER = "# AEGIS emergency contacts. Plain YAML; edit here or from Communications.\n"
MESSAGE_STATUSES = ("queued", "sent", "received", "note")
MESSAGE_TIME_FORMAT = "%Y-%m-%d-%H%M%S"


# ---------------------------------------------------------------- storage

def comms_dir(ctx: PluginContext) -> Path:
    return ctx.user_dir("comms")


def _read_yaml(path: Path) -> dict:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def load_contacts(folder: Path) -> list[dict]:
    raw = _read_yaml(folder / "contacts.yaml").get("contacts") or []
    contacts = []
    for item in raw:
        if isinstance(item, dict) and str(item.get("name") or "").strip():
            contacts.append({key: str(item.get(key) or "").strip() for key in CONTACT_FIELDS})
    return contacts


def add_contact(folder: Path, values: dict[str, str]) -> None:
    contacts = load_contacts(folder)
    contacts.append({key: values.get(key, "").strip() for key in CONTACT_FIELDS})
    cleaned = [{k: v for k, v in contact.items() if v} for contact in contacts]
    folder.mkdir(parents=True, exist_ok=True)
    body = yaml.safe_dump({"contacts": cleaned}, sort_keys=False, allow_unicode=True)
    (folder / "contacts.yaml").write_text(CONTACTS_HEADER + "\n" + body, encoding="utf-8")


def load_frequency_groups(ctx: PluginContext) -> tuple[str, list[dict]]:
    reference = _read_yaml(ctx.plugin_dir / "frequencies.yaml")
    local = _read_yaml(comms_dir(ctx) / "frequencies.yaml")
    groups = [g for g in (local.get("groups") or []) + (reference.get("groups") or []) if isinstance(g, dict)]
    return str(reference.get("notice") or "").strip(), groups


@dataclass
class Message:
    path: Path
    status: str
    subject: str
    sender: str
    recipient: str
    time: str
    body: str

    @property
    def label(self) -> str:
        return f"[{self.status.upper()}] {self.subject}"


def save_message(folder: Path, values: dict[str, str], status: str, now: datetime | None = None) -> Path:
    now = now or datetime.now()
    messages = folder / "messages"
    messages.mkdir(parents=True, exist_ok=True)
    path = messages / f"{now.strftime(MESSAGE_TIME_FORMAT)}.md"
    counter = 2
    while path.exists():
        path = messages / f"{now.strftime(MESSAGE_TIME_FORMAT)}-{counter}.md"
        counter += 1
    meta = {
        "type": "message",
        "status": status,
        "subject": values.get("subject", "").strip() or "(no subject)",
        "from": values.get("from", "").strip(),
        "to": values.get("to", "").strip(),
        "time": now.isoformat(sep=" ", timespec="seconds"),
    }
    front = yaml.safe_dump(meta, sort_keys=False, allow_unicode=True)
    path.write_text(f"---\n{front}---\n\n{values.get('message', '').strip()}\n", encoding="utf-8")
    return path


def load_messages(folder: Path) -> list[Message]:
    messages = []
    for path in sorted((folder / "messages").glob("*.md"), key=lambda p: p.stem, reverse=True):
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
        ))
    return messages


def set_message_status(message: Message, status: str) -> None:
    text = message.path.read_text(encoding="utf-8")
    meta, body = split_front_matter(text)
    meta["status"] = status
    front = yaml.safe_dump(meta, sort_keys=False, allow_unicode=True)
    message.path.write_text(f"---\n{front}---\n\n{body.strip()}\n", encoding="utf-8")


# ---------------------------------------------------------------- pages

def contact_text(contact: dict) -> str:
    lines = [contact["name"]]
    for key in ("role", "phone", "radio", "notes"):
        if contact.get(key):
            lines.append(f"{key.title()}: {contact[key]}")
    return "\n".join(lines)


def contacts_page(folder: Path) -> Page:
    def new_contact() -> Page:
        return FormPage("New Contact", [
            FormField("name", "Name", required=True),
            FormField("phone", "Phone"),
            FormField("role", "Role / relationship"),
            FormField("radio", "Radio / callsign / channel"),
            FormField("notes", "Notes"),
        ], lambda values: add_contact(folder, values))

    def rows():
        items = [("+ New Contact", new_contact)]
        for contact in load_contacts(folder):
            label = f"{contact['name']}  {contact['phone']}".strip()
            items.append((label, lambda c=contact: TextPage(c["name"], contact_text(c), "Contact")))
        return items

    return ListPage("Contacts", rows)


def frequency_text(entry: dict, group: dict) -> str:
    lines = [f"{entry.get('freq', '')} MHz {entry.get('mode', '')}".strip()]
    license_need = str(entry.get("license") or "")
    if license_need:
        lines.append(f"License: {license_need}")
    for note in (entry.get("note"), group.get("note")):
        if note:
            lines.append(str(note))
    return "\n".join(lines)


def frequencies_page(ctx: PluginContext) -> Page:
    notice, groups = load_frequency_groups(ctx)

    def group_page(group: dict) -> Page:
        def rows():
            return [
                (f"{e.get('name', '')}  {e.get('freq', '')} {e.get('mode', '')}",
                 lambda e=e: TextPage(str(e.get("name", "")), frequency_text(e, group), str(group.get("name", ""))))
                for e in group.get("entries") or [] if isinstance(e, dict)
            ]
        return ListPage(str(group.get("name", "Group")), rows)

    items = [MenuItem("About Transmitting", lambda: TextPage("Transmitting", notice, "Frequencies"))]
    items += [MenuItem(str(g.get("name", "Group")), lambda g=g: group_page(g)) for g in groups]
    return MenuPage("Frequencies", items)


def message_page(message: Message) -> Page:
    header = [f"From: {message.sender or '-'}", f"To: {message.recipient or '-'}", f"Time: {message.time}", ""]
    read = lambda: TextPage(message.subject, "\n".join(header) + message.body, message.status.title())
    items = [MenuItem("Read Message", read)]
    if message.status == "queued":
        items.append(MenuItem("Mark as Sent", lambda: _mark_sent(message)))
    return MenuPage(message.subject, items, intro=f"{message.status.title()} - {message.time}")


def _mark_sent(message: Message) -> Page:
    set_message_status(message, "sent")
    message.status = "sent"
    return TextPage("Marked Sent", f"{message.subject}\n\nStatus: sent", "Message Board")


def message_form(folder: Path, status: str) -> Page:
    title = "New Message" if status == "queued" else "Log Received"
    return FormPage(title, [
        FormField("to", "To"),
        FormField("from", "From"),
        FormField("subject", "Subject", required=True),
        FormField("message", "Message", multiline=True),
    ], lambda values: save_message(folder, values, status))


def board_page(folder: Path) -> Page:
    def rows():
        return [(m.label, lambda m=m: message_page(m)) for m in load_messages(folder)]
    return ListPage("Messages", rows, empty="No messages yet. Use New Message or Log Received.")


def create_screen(ctx: PluginContext) -> PageStack:
    folder = comms_dir(ctx)
    queued = sum(m.status == "queued" for m in load_messages(folder))
    root = MenuPage("Communications", [
        MenuItem("Emergency Contacts", lambda: contacts_page(folder)),
        MenuItem("Frequencies", lambda: frequencies_page(ctx)),
        MenuItem("Message Board", lambda: board_page(folder)),
        MenuItem("New Message", lambda: message_form(folder, "queued")),
        MenuItem("Log Received Message", lambda: message_form(folder, "received")),
    ], intro=f"Outgoing queue: {queued}" if queued else "")
    return PageStack(root)


def search(ctx: PluginContext, query: str) -> list[dict]:
    """Universal Search hook: contacts and messages containing ``query``."""
    term = query.lower()
    folder = comms_dir(ctx)
    results = []
    for contact in load_contacts(folder):
        if term in " ".join(contact.values()).lower():
            results.append({"title": contact["name"], "path": str(folder / "contacts.yaml"),
                            "source": "Contacts", "preview": f"{contact['phone']} {contact['role']}".strip()})
    for message in load_messages(folder):
        haystack = " ".join([message.subject, message.sender, message.recipient, message.body]).lower()
        if term in haystack:
            results.append({"title": message.subject, "path": str(message.path),
                            "source": "Messages", "preview": message.body[:80]})
    return results
