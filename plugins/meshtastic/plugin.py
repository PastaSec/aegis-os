"""AEGIS Meshtastic plugin: LoRa mesh messaging for the Communications queue.

The radio is reached through ``RadioLink`` only, so the rest of the plugin
does not depend on the meshtastic library's details (and tests can use a fake
radio). The library is optional: without it, the plugin explains how to
install it and everything else in AEGIS is unaffected.

Messages live in comms/messages/ (see aegis/messages.py):
- queued messages are sent oldest first and marked ``sent`` (via meshtastic);
- received texts are saved as ``received`` (via meshtastic).
"""
from __future__ import annotations

import threading
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from aegis.messages import Message, load_messages, queued_messages, save_message, set_message_status
from aegis.plugin_api import PluginContext
from aegis.plugin_kit import FormField, FormPage, ListPage, MenuItem, MenuPage, Page, PageStack, TextPage


MAX_PACKET_BYTES = 200
# The library default is 300 s; never freeze the operator's screen that long.
CONNECT_TIMEOUT_S = 15
BROADCAST = "^all"
SUBJECT_LENGTH = 40
SETUP_HELP = """Meshtastic sends short text messages over LoRa radio with no license, no cell service, and no Internet.

1. Get a Meshtastic radio for your region (US: 915 MHz), for example XIAO ESP32-S3 + Wio-SX1262, Heltec V3, or LilyGO T-Beam.
2. Flash it with the Meshtastic Web Flasher.
3. Plug it into the Pi by USB.
4. Install the library in the AEGIS environment:
   .venv/bin/pip install meshtastic
5. Set your region once:
   .venv/bin/meshtastic --set lora.region US
6. Open this plugin and choose Connect.

Messages are broadcast on the primary channel. See docs/HARDWARE_GUIDE.md."""


# ---------------------------------------------------------------- radio adapter

class RadioUnavailable(Exception):
    """The meshtastic library or a radio is not available."""


class RadioLink:
    """Thin wrapper over meshtastic.serial_interface.SerialInterface."""

    def __init__(self, on_text: Callable[[str, str], None]) -> None:
        self.on_text = on_text
        self.interface: Any = None

    def connect(self) -> None:
        try:
            import meshtastic.serial_interface  # type: ignore[import-not-found]
            from pubsub import pub  # type: ignore[import-not-found]
        except ImportError as exc:
            raise RadioUnavailable("The meshtastic package is not installed. See Setup Help.") from exc
        try:
            self.interface = meshtastic.serial_interface.SerialInterface(timeout=CONNECT_TIMEOUT_S)
        except (Exception, SystemExit) as exc:
            raise RadioUnavailable("No Meshtastic radio found on USB.") from exc
        pub.subscribe(self._on_receive, "meshtastic.receive.text")

    def _on_receive(self, packet: dict, interface: Any = None) -> None:
        text = str((packet.get("decoded") or {}).get("text") or "")
        sender = str(packet.get("fromId") or packet.get("from") or "unknown")
        if text:
            self.on_text(sender, text)

    def send_text(self, text: str) -> None:
        self.interface.sendText(text, destinationId=BROADCAST)

    def node_name(self) -> str:
        info = self.interface.getMyNodeInfo() or {}
        user = info.get("user") or {}
        return str(user.get("longName") or user.get("id") or "Meshtastic node")

    def nodes_heard(self) -> int:
        return max(len(getattr(self.interface, "nodes", None) or {}) - 1, 0)

    def close(self) -> None:
        if self.interface is not None:
            self.interface.close()
            self.interface = None


RADIO_FACTORY: Callable[[Callable[[str, str], None]], Any] = RadioLink


# ---------------------------------------------------------------- message logic

def split_text(text: str, limit: int = MAX_PACKET_BYTES) -> list[str]:
    """Split text into packets of at most ``limit`` UTF-8 bytes, numbered if more than one."""
    text = " ".join(text.split())
    if len(text.encode("utf-8")) <= limit:
        return [text]
    room = limit - len("(99/99) ")
    parts, current = [], ""
    for word in text.split(" "):
        while len(word.encode("utf-8")) > room:
            cut = room
            while len(word[:cut].encode("utf-8")) > room:
                cut -= 1
            if current:
                parts.append(current)
                current = ""
            parts.append(word[:cut])
            word = word[cut:]
        candidate = f"{current} {word}".strip()
        if len(candidate.encode("utf-8")) > room:
            parts.append(current)
            current = word
        else:
            current = candidate
    if current:
        parts.append(current)
    return [f"({i}/{len(parts)}) {part}" for i, part in enumerate(parts, start=1)]


def message_text(message: Message) -> str:
    prefix = f"{message.subject}: " if message.subject and message.subject != "(no subject)" else ""
    return f"{prefix}{message.body}".strip()


class Mesh:
    def __init__(self, ctx: PluginContext) -> None:
        self.comms = ctx.user_dir("comms")
        self.radio: Any = None
        self.problem = ""
        self.received = 0
        self._lock = threading.Lock()

    # -- radio
    def connect(self) -> Page:
        self.disconnect()
        radio = RADIO_FACTORY(self.store_received)
        try:
            radio.connect()
        except RadioUnavailable as exc:
            self.problem = str(exc)
            return TextPage("Not Connected", f"{exc}\n\n{SETUP_HELP}", "Meshtastic")
        self.radio, self.problem = radio, ""
        return TextPage("Connected", f"Connected to {radio.node_name()}.\nNodes heard: {radio.nodes_heard()}", "Meshtastic")

    def disconnect(self) -> None:
        if self.radio is not None:
            try:
                self.radio.close()
            finally:
                self.radio = None

    def status(self) -> str:
        if self.radio is None:
            return self.problem or "Not connected"
        return f"{self.radio.node_name()} - {self.radio.nodes_heard()} nodes heard"

    # -- receive (called from the radio's thread)
    def store_received(self, sender: str, text: str) -> None:
        subject = text if len(text) <= SUBJECT_LENGTH else text[: SUBJECT_LENGTH - 3] + "..."
        with self._lock:
            save_message(self.comms, {"from": sender, "subject": subject, "message": text},
                         "received", datetime.now(), via="meshtastic")
            self.received += 1

    # -- send
    def send(self, text: str) -> int:
        packets = split_text(text)
        for packet in packets:
            self.radio.send_text(packet)
        return len(packets)

    def send_queue(self) -> Page:
        if self.radio is None:
            return TextPage("Not Connected", "Connect to a radio first.", "Meshtastic")
        sent = failed = 0
        for message in queued_messages(self.comms):
            try:
                self.send(message_text(message))
                set_message_status(message, "sent", via="meshtastic")
                sent += 1
            except Exception:
                failed += 1
        note = f"Sent {sent} message(s)." + (f"\n{failed} failed and stay queued." if failed else "")
        return TextPage("Queue", note, "Meshtastic")

    def send_form(self) -> Page:
        def submit(values: dict[str, str]) -> Page:
            if self.radio is None:
                save_message(self.comms, {"subject": values["message"][:SUBJECT_LENGTH], "message": values["message"]}, "queued")
                return TextPage("Queued", "Not connected. Saved to the outgoing queue.", "Meshtastic")
            count = self.send(values["message"])
            save_message(self.comms, {"subject": values["message"][:SUBJECT_LENGTH], "message": values["message"]},
                         "sent", via="meshtastic")
            return TextPage("Sent", f"Broadcast in {count} packet(s).", "Meshtastic")
        return FormPage("Send", [FormField("message", "Message", multiline=True, required=True)], submit)

    def inbox_page(self) -> Page:
        def rows():
            return [(m.label, lambda m=m: TextPage(m.subject, f"From: {m.sender}\nTime: {m.time}\n\n{m.body}", "Received"))
                    for m in load_messages(self.comms) if m.via == "meshtastic"]
        return ListPage("Mesh Messages", rows, empty="Nothing sent or received over Meshtastic yet.")


class MeshRoot(MenuPage):
    """Menu whose status and labels reflect the live radio state."""

    def __init__(self, mesh: Mesh) -> None:
        self.mesh = mesh
        super().__init__("Meshtastic", [])
        self.on_resume()

    def on_resume(self) -> None:
        queued = len(queued_messages(self.mesh.comms))
        self.items = [
            MenuItem("Reconnect" if self.mesh.radio else "Connect", self.mesh.connect),
            MenuItem(f"Send Queue ({queued})", self.mesh.send_queue),
            MenuItem("Send Message", self.mesh.send_form),
            MenuItem("Mesh Messages", self.mesh.inbox_page),
            MenuItem("Setup Help", lambda: TextPage("Setup", SETUP_HELP, "Meshtastic")),
        ]
        self.intro = self.mesh.status()

    def status(self) -> str:
        return "Connected" if self.mesh.radio else "Offline"


def create_screen(ctx: PluginContext) -> PageStack:
    return PageStack(MeshRoot(Mesh(ctx)))
