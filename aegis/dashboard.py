from textual.app import App, ComposeResult
from textual.events import Key
from textual.widgets import Static

from aegis.core.router import Router
from aegis.inventory import FIELD_NAMES, create_item, read_fields, set_field
from aegis.inventory import categories as inventory_categories, items as inventory_items
from aegis.journal import DEFAULT_CATEGORY, create_entry
from aegis.journal import categories as journal_categories, entries as journal_entries
from aegis.knowledge import load_document, load_packs
from aegis.models.document_viewer import DocumentViewState
from aegis.models.text_input import InputOutcome, TextInput
from aegis.models.knowledge_navigator import navigator_entries, parent_path, root_path
from aegis.plugin_host import PluginHost
from aegis.plugins import discover_plugins
from aegis.operator import (
    get_position,
    load_operator_state,
    record_recent,
    resolve_document_refs,
    save_operator_state,
    set_position,
    toggle_favorite,
)
from aegis.screens.hardware import render_hardware_screen
from aegis.screens.inventory import (
    render_inventory_category_screen,
    render_inventory_field_screen,
    render_inventory_item_screen,
    render_inventory_new_screen,
    render_inventory_screen,
)
from aegis.screens.journal import (
    render_journal_category_screen,
    render_journal_editor_screen,
    render_journal_entry_screen,
    render_journal_screen,
)
from aegis.screens.knowledge import (
    document_line_count,
    render_document_screen,
    render_knowledge_screen,
    render_pack_details_screen,
    render_pack_screen,
)
from aegis.monitor import get_system_state
from aegis.screens.home import render_home_screen
from aegis.screens.operator import render_operator_documents_screen
from aegis.screens.placeholder import render_placeholder_screen
from aegis.screens.plugins import render_plugin_list_screen, render_plugin_screen
from aegis.screens.search import render_search_input_screen, render_search_results_screen
from aegis.screens.system import render_system_screen
from aegis.search import parse_filter, search_all
from aegis.settings import find_profile, load_settings, ordered_home_items


HOME_ITEMS = [
    "Knowledge",
    "Recent Documents",
    "Favorites",
    "Field Journal",
    "Inventory",
    "Communications",
    "Navigation",
    "Hardware",
    "Plugins",
    "System",
]

# Home items whose screens are provided by a plugin declaring the capability.
CAPABILITY_ITEMS = {"Communications": "communications", "Navigation": "navigation"}

# Views where the keyboard types text instead of triggering shortcuts.
TEXT_INPUT_VIEWS = {"search_input", "journal_editor", "inventory_field", "inventory_new"}


class AegisDashboard(App):
    CSS = """
    Screen {
        background: black;
    }

    #screen {
        background: black;
        color: white;
        width: 100%;
        height: 100%;
        padding: 0 1;
    }
    """

    BINDINGS = [
        ("q", "quit", "Quit"),
        ("escape", "back", "Back"),
        ("up,k", "cursor_up", "Up"),
        ("down,j", "cursor_down", "Down"),
        ("pageup", "page_up", "Page Up"),
        ("pagedown", "page_down", "Page Down"),
        ("home", "document_home", "Top"),
        ("end", "document_end", "Bottom"),
        ("enter", "select", "Select"),
        ("/", "search", "Search"),
        ("r", "refresh", "Refresh"),
    ]

    def __init__(self):
        super().__init__()
        self.router = Router()
        self.selected = 0

        self.packs = []
        self.plugins = []
        self.home_items = list(HOME_ITEMS)
        self.plugin_host = PluginHost()
        self.current_plugin_session = None
        self.journal_categories = []
        self.inventory_categories = []
        self.operator_state = load_operator_state()
        self.recent_documents = []
        self.favorite_documents = []

        self.current_pack = None
        self.current_doc = None
        self.current_knowledge_path = None

        self.current_journal_category = None
        self.current_journal_entry = None

        self.current_inventory_category = None
        self.current_inventory_item = None

        self.search_query = ""
        self.search_results = []
        self.text_input = TextInput()
        self.editing_category = DEFAULT_CATEGORY
        self.editing_field = ""
        self.document_view = DocumentViewState()

    @property
    def view(self) -> str:
        return self.router.route_name

    def navigate(self, view: str) -> None:
        route = self.router.go(view, selected=0, current_selected=self.selected)
        self.selected = route.selected

    def replace_view(self, view: str) -> None:
        route = self.router.replace(view, selected=0)
        self.selected = route.selected

    def compose(self) -> ComposeResult:
        yield Static("", id="screen")

    def on_mount(self) -> None:
        self.refresh_data()
        self.draw()
        self.set_interval(2, self.tick)

    def tick(self) -> None:
        if self.view == "home":
            self.draw()
        elif self.view == "plugin" and self.current_plugin_session:
            # Plugins showing background work (scans, radio) redraw while it runs,
            # and once more when it finishes.
            live = self.plugin_host.call(self.current_plugin_session, "is_live", default=False) is True
            if live or getattr(self, "_plugin_was_live", False):
                self.draw()
            self._plugin_was_live = live

    def reload_home_items(self) -> None:
        """Home order follows the active community profile (never drops items)."""
        settings = load_settings()
        self.home_items = ordered_home_items(HOME_ITEMS, find_profile(settings.profile) if settings.profile else None)

    def refresh_data(self) -> None:
        self.reload_home_items()
        self.packs = load_packs()
        self.plugins = discover_plugins()
        self.journal_categories = journal_categories()
        self.inventory_categories = inventory_categories()
        self.operator_state = load_operator_state()
        self.refresh_operator_documents()

    def refresh_operator_documents(self) -> None:
        self.recent_documents = resolve_document_refs(self.operator_state.recent)
        self.favorite_documents = resolve_document_refs(self.operator_state.favorites)

    def save_operator_state(self) -> None:
        save_operator_state(self.operator_state)
        self.refresh_operator_documents()

    def write(self, text: str) -> None:
        self.query_one("#screen", Static).update(text)

    def action_refresh(self) -> None:
        if self.view == "plugin" and self.current_plugin_session:
            self.plugin_host.call(self.current_plugin_session, "refresh")
            self.draw()
            return
        self.refresh_data()
        self.draw()

    def action_search(self) -> None:
        self.navigate("search_input")
        self.search_query = ""
        self.draw()

    def capability_plugin(self, capability: str):
        for plugin in self.plugins:
            if plugin.capability == capability and plugin.has_screen:
                return plugin
        return None

    def open_plugin(self, plugin) -> None:
        self.current_plugin_session = self.plugin_host.open(plugin)
        self.navigate("plugin")

    def adopt_plugin_selection(self) -> None:
        if self.current_plugin_session:
            value = self.plugin_host.call(self.current_plugin_session, "selection", default=None)
            if isinstance(value, int):
                self.selected = value

    def on_key(self, event: Key) -> None:
        if self.view == "plugin" and self.current_plugin_session:
            consumed = self.plugin_host.call(
                self.current_plugin_session, "handle_key", event.key, event.character, default=False
            )
            if consumed is True:
                event.stop()
                event.prevent_default()
                self.adopt_plugin_selection()
                self.draw()
            return

        if self.view == "document" and event.key.lower() == "f":
            event.stop()
            self.action_toggle_favorite()
            return

        if self.view not in TEXT_INPUT_VIEWS:
            return

        # Text entry owns every key. Without prevent_default the App bindings
        # also fire: "q" would quit and Enter would act on the next screen.
        event.stop()
        event.prevent_default()

        if self.view != "search_input":
            self.handle_text_key(event.key, event.character)
            return

        if event.key == "enter":
            self.search_results = search_all(self.search_query)
            if self.search_query.strip() and parse_filter(self.search_query).kind == "":
                self.search_results += self.plugin_host.search(self.plugins, self.search_query.strip())
            self.replace_view("search_results")
            self.draw()
            return

        if event.key == "backspace":
            self.search_query = self.search_query[:-1]
            self.draw()
            return

        if event.key == "escape":
            self.action_back()
            return

        if len(event.character or "") == 1:
            self.search_query += event.character
            self.draw()

    def start_text_input(self, view: str, text: str = "", multiline: bool = False) -> None:
        self.text_input = TextInput(text=text, multiline=multiline)
        self.navigate(view)

    def handle_text_key(self, key: str, character: str | None) -> None:
        outcome = self.text_input.handle_key(key, character)
        if outcome == InputOutcome.SUBMIT:
            self.submit_text_input()
        if outcome != InputOutcome.NONE:
            self.action_back()
            return
        self.draw()

    def submit_text_input(self) -> None:
        value = self.text_input.value
        if not value:
            return
        if self.view == "journal_editor":
            create_entry(self.editing_category, value)
            self.journal_categories = journal_categories()
        elif self.view == "inventory_field" and self.current_inventory_item:
            set_field(self.current_inventory_item, self.editing_field, value)
        elif self.view == "inventory_new" and self.current_inventory_category:
            create_item(self.current_inventory_category, value)

    def action_back(self) -> None:
        if self.view == "document":
            self.save_document_position()
        elif self.view == "pack" and self.current_pack and self.current_knowledge_path:
            root = root_path(self.current_pack)
            if root and self.current_knowledge_path != root:
                self.current_knowledge_path = parent_path(self.current_pack, self.current_knowledge_path)
                self.selected = 0
                self.draw()
                return
        route = self.router.back()
        self.selected = route.selected
        self.draw()

    def document_total_lines(self) -> int:
        return document_line_count(self.current_doc)

    def scroll_document(self, amount: int) -> None:
        self.document_view.scroll(amount, self.document_total_lines())
        self.save_document_position()
        self.draw()

    def save_document_position(self) -> None:
        if self.current_doc:
            set_position(self.operator_state, self.current_doc, self.document_view.offset)
            self.save_operator_state()

    def open_document(self, document) -> None:
        self.current_doc = document
        self.document_view.offset = get_position(self.operator_state, document)
        self.document_view.scroll(0, self.document_total_lines())
        record_recent(self.operator_state, document)
        self.save_operator_state()
        self.navigate("document")

    def item_count(self) -> int:
        if self.view == "home":
            return len(self.home_items)
        if self.view == "knowledge":
            return len(self.packs)
        if self.view == "pack_details":
            return 0
        if self.view == "pack" and self.current_pack:
            return len(navigator_entries(self.current_pack, self.current_knowledge_path))
        if self.view == "recent_documents":
            return len(self.recent_documents)
        if self.view == "favorites":
            return len(self.favorite_documents)
        if self.view == "journal":
            return len(self.journal_categories) + 1
        if self.view == "journal_category" and self.current_journal_category:
            return len(journal_entries(self.current_journal_category)) + 1
        if self.view == "inventory":
            return len(self.inventory_categories)
        if self.view == "inventory_category" and self.current_inventory_category:
            return len(inventory_items(self.current_inventory_category)) + 1
        if self.view == "inventory_item":
            return len(FIELD_NAMES)
        if self.view == "search_results":
            return len(self.search_results)
        if self.view == "plugin_list":
            return len(self.plugins)
        if self.view == "plugin" and self.current_plugin_session:
            return self.plugin_host.item_count(self.current_plugin_session)
        if self.view in ["hardware", "system", "placeholder"]:
            return 0
        return 0

    def action_cursor_up(self) -> None:
        if self.view == "document":
            self.scroll_document(-1)
            return

        count = self.item_count()
        if count:
            self.selected = (self.selected - 1) % count
        self.draw()

    def action_cursor_down(self) -> None:
        if self.view == "document":
            self.scroll_document(1)
            return

        count = self.item_count()
        if count:
            self.selected = (self.selected + 1) % count
        self.draw()

    def action_page_up(self) -> None:
        if self.view == "document":
            self.document_view.page_up(self.document_total_lines())
            self.save_document_position()
            self.draw()

    def action_page_down(self) -> None:
        if self.view == "document":
            self.document_view.page_down(self.document_total_lines())
            self.save_document_position()
            self.draw()

    def action_document_home(self) -> None:
        if self.view == "document":
            self.document_view.home()
            self.save_document_position()
            self.draw()

    def action_document_end(self) -> None:
        if self.view == "document":
            self.document_view.end(self.document_total_lines())
            self.save_document_position()
            self.draw()

    def action_toggle_favorite(self) -> None:
        if self.view != "document" or not self.current_doc:
            return

        toggle_favorite(self.operator_state, self.current_doc)
        self.save_operator_state()
        self.draw()

    def action_select(self) -> None:
        if self.view == "home":
            item = self.home_items[self.selected]
            if item == "Knowledge":
                self.navigate("knowledge")
            elif item == "Recent Documents":
                self.navigate("recent_documents")
            elif item == "Favorites":
                self.navigate("favorites")
            elif item == "Field Journal":
                self.navigate("journal")
            elif item == "Inventory":
                self.navigate("inventory")
            elif item == "Hardware":
                self.navigate("hardware")
            elif item in CAPABILITY_ITEMS and self.capability_plugin(CAPABILITY_ITEMS[item]):
                self.open_plugin(self.capability_plugin(CAPABILITY_ITEMS[item]))
            elif item == "Plugins":
                self.navigate("plugin_list")
            elif item == "System":
                self.navigate("system")
            else:
                self.navigate("placeholder")

        elif self.view == "knowledge" and self.packs:
            self.current_pack = self.packs[self.selected]
            self.navigate("pack_details")

        elif self.view == "pack_details" and self.current_pack:
            self.current_knowledge_path = root_path(self.current_pack)
            self.navigate("pack")

        elif self.view == "pack" and self.current_pack:
            entries = navigator_entries(self.current_pack, self.current_knowledge_path)
            if entries:
                entry = entries[self.selected]
                if entry.is_folder:
                    self.current_knowledge_path = entry.path
                    self.selected = 0
                elif entry.document:
                    self.open_document(entry.document)

        elif self.view == "recent_documents" and self.recent_documents:
            self.open_document(self.recent_documents[self.selected])

        elif self.view == "favorites" and self.favorite_documents:
            self.open_document(self.favorite_documents[self.selected])

        elif self.view == "journal":
            if self.selected == 0:
                self.editing_category = DEFAULT_CATEGORY
                self.start_text_input("journal_editor", multiline=True)
            elif self.journal_categories:
                self.current_journal_category = self.journal_categories[self.selected - 1]
                self.navigate("journal_category")

        elif self.view == "journal_category":
            if self.selected == 0:
                self.editing_category = self.current_journal_category
                self.start_text_input("journal_editor", multiline=True)
            else:
                entries = journal_entries(self.current_journal_category)
                if entries:
                    self.current_journal_entry = entries[self.selected - 1]
                    self.navigate("journal_entry")

        elif self.view == "inventory" and self.inventory_categories:
            self.current_inventory_category = self.inventory_categories[self.selected]
            self.navigate("inventory_category")

        elif self.view == "inventory_category":
            if self.selected == 0:
                self.start_text_input("inventory_new")
            else:
                items = inventory_items(self.current_inventory_category)
                if items:
                    self.current_inventory_item = items[self.selected - 1]
                    self.navigate("inventory_item")

        elif self.view == "inventory_item" and self.current_inventory_item:
            self.editing_field = FIELD_NAMES[self.selected]
            current = read_fields(self.current_inventory_item).get(self.editing_field, "")
            self.start_text_input("inventory_field", text=current)

        elif self.view == "plugin_list" and self.plugins:
            self.open_plugin(self.plugins[self.selected])

        elif self.view == "plugin" and self.current_plugin_session:
            self.plugin_host.call(self.current_plugin_session, "select", self.selected)
            self.adopt_plugin_selection()

        elif self.view == "search_results" and self.search_results:
            result = self.search_results[self.selected]
            source = result.pack_name.split("/", 1)[1] if "/" in result.pack_name else result.pack_name
            self.current_doc = load_document(result.path, source)
            self.current_pack = None
            self.current_knowledge_path = None
            self.open_document(self.current_doc)

        self.draw()

    def draw(self) -> None:
        if self.view == "home":
            self.reload_home_items()
            state = get_system_state()
            self.write(render_home_screen(state, self.home_items, self.selected))

        elif self.view == "knowledge":
            self.write(render_knowledge_screen(self.packs, self.selected))

        elif self.view == "pack_details":
            self.write(render_pack_details_screen(self.current_pack))

        elif self.view == "pack":
            entries = navigator_entries(self.current_pack, self.current_knowledge_path)
            self.write(render_pack_screen(self.current_pack, entries, self.selected, self.current_knowledge_path))

        elif self.view == "recent_documents":
            self.write(render_operator_documents_screen("Recent Documents", self.recent_documents, self.selected))

        elif self.view == "favorites":
            self.write(render_operator_documents_screen("Favorites", self.favorite_documents, self.selected))

        elif self.view == "document":
            self.write(render_document_screen(self.current_doc, self.document_view.offset, self.document_view.height))

        elif self.view == "journal":
            self.write(render_journal_screen(self.journal_categories, self.selected))

        elif self.view == "journal_category":
            self.write(render_journal_category_screen(self.current_journal_category, self.selected))

        elif self.view == "journal_entry":
            self.write(render_journal_entry_screen(self.current_journal_entry))

        elif self.view == "inventory":
            self.write(render_inventory_screen(self.inventory_categories, self.selected))

        elif self.view == "inventory_category":
            self.write(render_inventory_category_screen(self.current_inventory_category, self.selected))

        elif self.view == "inventory_item":
            self.write(render_inventory_item_screen(self.current_inventory_item, self.selected))

        elif self.view == "inventory_field":
            self.write(render_inventory_field_screen(self.current_inventory_item, self.editing_field, self.text_input.text))

        elif self.view == "inventory_new":
            self.write(render_inventory_new_screen(self.current_inventory_category, self.text_input.text))

        elif self.view == "journal_editor":
            self.write(render_journal_editor_screen(self.editing_category, self.text_input.text))

        elif self.view == "search_input":
            self.write(render_search_input_screen(self.search_query))

        elif self.view == "search_results":
            self.write(render_search_results_screen(self.search_results, self.selected))

        elif self.view == "hardware":
            state = get_system_state()
            self.write(render_hardware_screen(state))

        elif self.view == "system":
            settings = load_settings()
            profile = find_profile(settings.profile) if settings.profile else None
            self.write(render_system_screen(self.plugins, settings.unit_name, profile.name if profile else "Default"))

        elif self.view == "plugin_list":
            self.write(render_plugin_list_screen(self.plugins, self.selected))

        elif self.view == "plugin" and self.current_plugin_session:
            self.write(render_plugin_screen(self.plugin_host, self.current_plugin_session, self.selected))

        elif self.view == "placeholder":
            self.write(render_placeholder_screen())


def run_dashboard() -> None:
    AegisDashboard().run()
