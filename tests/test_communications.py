import asyncio
import sys

import yaml

from aegis.dashboard import HOME_ITEMS, AegisDashboard
from aegis.plugin_host import PluginHost
from aegis.plugin_kit import FormField, FormPage, ListPage, MenuItem, MenuPage, PageStack, TextPage
from aegis.plugins import discover_plugins


def open_comms():
    plugin = next(p for p in discover_plugins() if p.plugin_id == "communications")
    host = PluginHost()
    session = host.open(plugin)
    assert session.ok, session.error
    return host, session, sys.modules["aegis_plugin_communications"]


# ---------- plugin kit ----------

def test_page_stack_push_pop_and_selection_restore():
    stack = PageStack(MenuPage("Root", [MenuItem("A", lambda: TextPage("A", "x")), MenuItem("B", lambda: None)]))
    stack.select(0)
    assert isinstance(stack.top, TextPage) and stack.selection() == 0
    assert stack.handle_key("escape", None) is True
    assert stack.selection() == 0 and isinstance(stack.top, MenuPage)
    assert stack.handle_key("escape", None) is False, "Esc on the first page returns to Runtime"


def test_form_collects_fields_and_requires_required():
    saved = {}
    form = FormPage("F", [FormField("name", "Name", required=True), FormField("note", "Note", multiline=True)],
                    lambda values: saved.update(values))
    stack = PageStack(ListPage("L", lambda: [("+ New", lambda: form)]))
    stack.select(0)
    assert stack.item_count() == 0, "forms own the keyboard"
    stack.handle_key("enter", None)
    assert form.index == 0, "required field blocks"
    for ch in "Ann":
        stack.handle_key(ch, ch)
    stack.handle_key("enter", None)
    stack.handle_key("q", "q")
    stack.handle_key("enter", None)
    stack.handle_key("r", "r")
    assert stack.handle_key("escape", None) is True
    assert saved == {"name": "Ann", "note": "q\nr"}
    assert isinstance(stack.top, ListPage)


def test_single_line_escape_cancels_form():
    saved = {}
    stack = PageStack(ListPage("L", lambda: [("+", lambda: FormPage("F", [FormField("a", "A")], saved.update))]))
    stack.select(0)
    stack.handle_key("x", "x")
    stack.handle_key("escape", None)
    assert saved == {} and isinstance(stack.top, ListPage)


# ---------- communications plugin ----------

def test_comms_is_the_communications_capability():
    plugin = next(p for p in discover_plugins() if p.plugin_id == "communications")
    assert plugin.capability == "communications" and plugin.has_screen


def test_frequency_reference_is_well_formed():
    _, session, mod = open_comms()
    notice, groups = mod.load_frequency_groups(session.screen.pages[0].items and build_ctx())
    assert "97.403" in notice
    names = [g["name"] for g in groups]
    assert "Weather (NOAA)" in names and "FRS / GMRS" in names
    frs = next(g for g in groups if g["name"] == "FRS / GMRS")["entries"]
    assert len(frs) == 22
    for group in groups:
        for entry in group["entries"]:
            float(entry["freq"])
            assert entry["license"] in {"none", "GMRS", "amateur", "receive-only"}


def build_ctx():
    from aegis.plugin_host import build_context

    plugin = next(p for p in discover_plugins() if p.plugin_id == "communications")
    return build_context(plugin)


def test_contacts_and_messages_round_trip(isolated_user_root):
    _, _, mod = open_comms()
    folder = isolated_user_root / "comms"
    mod.add_contact(folder, {"name": "Neighbor Sam", "phone": "555-0100", "radio": "GMRS ch 20"})
    contacts = mod.load_contacts(folder)
    assert contacts[-1]["name"] == "Neighbor Sam"
    assert any(c["name"] == "Poison Control" for c in contacts), "existing contacts kept"
    path = mod.save_message(folder, {"to": "EOC", "subject": "Road blocked", "message": "Tree on Elm"}, "queued")
    (message,) = mod.load_messages(folder)
    assert message.status == "queued" and message.subject == "Road blocked"
    mod.set_message_status(message, "sent")
    assert mod.load_messages(folder)[0].status == "sent"
    assert "Tree on Elm" in path.read_text(encoding="utf-8")


async def _home_comms_new_contact():
    app = AegisDashboard()
    async with app.run_test() as pilot:
        app.selected = HOME_ITEMS.index("Communications")
        await pilot.press("enter")
        view = app.view
        await pilot.press("enter")             # Emergency Contacts
        await pilot.press("enter")             # + New Contact
        for ch in "Quinn":
            await pilot.press(ch)
        await pilot.press("enter")             # -> phone
        for ch in "555":
            await pilot.press(ch)
        for _ in range(4):
            await pilot.press("enter")         # skip remaining fields, submit
        after_form = app.view
        await pilot.press("escape")            # back to comms menu
        await pilot.press("escape")            # back to Home
        return view, after_form, app.view


def test_home_communications_opens_plugin_and_saves_contact(isolated_user_root):
    view, after_form, final = asyncio.run(_home_comms_new_contact())
    assert view == "plugin" and after_form == "plugin" and final == "home"
    data = yaml.safe_load((isolated_user_root / "comms" / "contacts.yaml").read_text(encoding="utf-8"))
    assert {"name": "Quinn", "phone": "555"} in data["contacts"]
