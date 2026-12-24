import sys

import pytest

from aegis.messages import load_messages, queued_messages, save_message
from aegis.plugin_host import PluginHost, build_context
from aegis.plugins import discover_plugins


class FakeRadio:
    """Stands in for RadioLink: records packets, can simulate receive."""

    instances: list["FakeRadio"] = []

    def __init__(self, on_text):
        self.on_text = on_text
        self.sent: list[str] = []
        self.fail = False
        FakeRadio.instances.append(self)

    def connect(self):
        pass

    def send_text(self, text):
        if self.fail:
            raise OSError("radio busy")
        self.sent.append(text)

    def node_name(self):
        return "AEGIS-1"

    def nodes_heard(self):
        return 3

    def close(self):
        pass


@pytest.fixture
def mesh_module(monkeypatch):
    plugin = next(p for p in discover_plugins() if p.plugin_id == "meshtastic")
    session = PluginHost().open(plugin)
    assert session.ok, session.error
    mod = sys.modules["aegis_plugin_meshtastic"]
    FakeRadio.instances.clear()
    monkeypatch.setattr(mod, "RADIO_FACTORY", FakeRadio)
    return mod, build_context(plugin)


def test_split_text_respects_packet_limit():
    mod = sys.modules.get("aegis_plugin_meshtastic")
    if mod is None:
        PluginHost().open(next(p for p in discover_plugins() if p.plugin_id == "meshtastic"))
        mod = sys.modules["aegis_plugin_meshtastic"]
    assert mod.split_text("short note") == ["short note"]
    long = "word " * 120 + "x" * 450
    packets = mod.split_text(long)
    assert len(packets) > 1
    assert all(len(p.encode("utf-8")) <= mod.MAX_PACKET_BYTES for p in packets)
    assert packets[0].startswith(f"(1/{len(packets)}) ")
    unicode_packets = mod.split_text("°" * 400)
    assert all(len(p.encode("utf-8")) <= mod.MAX_PACKET_BYTES for p in unicode_packets)


def test_without_library_connect_explains_setup(monkeypatch, mesh_module):
    mod, ctx = mesh_module
    monkeypatch.setattr(mod, "RADIO_FACTORY", mod.RadioLink)
    monkeypatch.setitem(sys.modules, "meshtastic", None)  # import fails
    mesh = mod.Mesh(ctx)
    page = mesh.connect()
    assert page.title == "Not Connected"
    assert "pip install meshtastic" in "\n".join(page.lines)
    assert mesh.radio is None


def test_send_queue_marks_messages_sent_oldest_first(mesh_module, isolated_user_root):
    mod, ctx = mesh_module
    comms = isolated_user_root / "comms"
    from datetime import datetime

    save_message(comms, {"subject": "First", "message": "one"}, "queued", datetime(2026, 12, 24, 9, 0, 0))
    save_message(comms, {"subject": "Second", "message": "two"}, "queued", datetime(2026, 12, 24, 9, 5, 0))
    mesh = mod.Mesh(ctx)
    mesh.connect()
    page = mesh.send_queue()
    assert "Sent 2" in "\n".join(page.lines)
    assert FakeRadio.instances[-1].sent == ["First: one", "Second: two"]
    assert queued_messages(comms) == []
    assert all(m.via == "meshtastic" for m in load_messages(comms))


def test_failed_send_stays_queued(mesh_module, isolated_user_root):
    mod, ctx = mesh_module
    comms = isolated_user_root / "comms"
    save_message(comms, {"subject": "Hold", "message": "x"}, "queued")
    mesh = mod.Mesh(ctx)
    mesh.connect()
    FakeRadio.instances[-1].fail = True
    assert "failed" in "\n".join(mesh.send_queue().lines)
    assert len(queued_messages(comms)) == 1


def test_received_text_is_logged(mesh_module, isolated_user_root):
    mod, ctx = mesh_module
    mesh = mod.Mesh(ctx)
    mesh.connect()
    FakeRadio.instances[-1].on_text("!a1b2c3", "Shelter open at the school gym")
    (message,) = load_messages(isolated_user_root / "comms")
    assert message.status == "received" and message.via == "meshtastic"
    assert message.sender == "!a1b2c3" and "school gym" in message.body


def test_send_while_offline_queues(mesh_module, isolated_user_root):
    mod, ctx = mesh_module
    mesh = mod.Mesh(ctx)
    form = mesh.send_form()
    page = form.on_submit({"message": "Need water at Elm"})
    assert page.title == "Queued"
    assert len(queued_messages(isolated_user_root / "comms")) == 1


def test_root_menu_reflects_connection(mesh_module):
    mod, ctx = mesh_module
    root = mod.MeshRoot(mod.Mesh(ctx))
    assert root.status() == "Offline" and root.items[0].label == "Connect"
    root.mesh.connect()
    root.on_resume()
    assert root.status() == "Connected" and root.items[0].label == "Reconnect"
    assert "AEGIS-1" in root.intro
