# AEGIS OS
# Plugin Specification

Version: v0.23.0-alpha
Status: Platform Contract

---

# Purpose

This document defines the AEGIS Runtime plugin contract.

Plugins let operational capabilities be added without modifying the Runtime
core. Sprint 018 introduced metadata, discovery, and read-only registration.
Sprint 019 adds plugin screens: a plugin may declare an `entry` that the
Runtime loads lazily, inside a guard, when the operator opens it.

---

# Plugin Layout

Each plugin is a self-contained directory under `plugins/`:

```text
plugins/
└── <plugin-id>/
    ├── plugin.yaml
    └── plugin.py        (optional, named by entry)
```

Plugins may keep private plain-file data in `state/plugins/<plugin-id>/`
(`PluginContext.data_dir`). Actions, assets, and background lifecycle hooks are
not part of the current contract.

`plugins/` may be empty. An empty plugin directory is valid and results in zero
discovered plugins.

---

# Plugin Identity

Plugin IDs should be stable lowercase slugs.

Allowed characters:

```text
a-z
0-9
-
_
```

The plugin directory name should match the manifest `id`.

---

# Manifest Contract

The manifest file is `plugin.yaml` at the plugin directory root.

Required fields:

```yaml
id: diagnostics
name: Diagnostics
version: 0.1.0
```

Optional fields:

```yaml
description: Field diagnostics and self-tests.
icon: DIAG
status: experimental
category: Operations
capability: ""
entry: ""
```

`capability` (v0.21) names a built-in Home capability the plugin provides:
`communications` or `navigation`. Home opens the first plugin (by id) that
declares it and has a screen; otherwise Home shows the placeholder.

Allowed `status` values:

- `experimental`
- `available`
- `disabled`

`entry` names the plugin screen factory as `<file>.py:<factory>`, relative to
the plugin directory. It must end in `.py`, name a valid Python identifier, and
stay inside the plugin directory (no absolute paths, no `..`). A manifest with
a malformed `entry` is invalid and skipped.

YAML note: unquoted `yes`, `no`, `on`, and `off` are booleans. Quote such ids.

Unknown fields are tolerated and preserved for future Runtime behavior.

---

# Discovery

Runtime discovers plugins at startup by scanning `plugins/` for subdirectories
that contain a valid `plugin.yaml`.

Discovery rules:

- Directories without `plugin.yaml` are skipped.
- Dotfiles and non-directory entries are ignored.
- Manifests missing a required field are skipped.
- Unreadable or malformed manifests are skipped.
- Plugin ids are unique (case-insensitive). When two directories declare the
  same id, the first in directory order is registered and later duplicates
  are skipped.
- Discovery is deterministic, sorted by plugin id.

Discovery must never raise. A broken or malformed plugin must never break
Runtime startup.

---

# Plugin Screens

A plugin with an `entry` appears under Home > Plugins. Opening it calls the
factory with a `PluginContext` (`aegis/plugin_api.py`):

```python
from aegis.plugin_api import PluginContext


class MyScreen:
    def __init__(self, ctx: PluginContext) -> None:
        self.ctx = ctx

    def render(self, selected: int) -> str:      # required: body text
        return "Hello from my plugin"

    def status(self) -> str:                      # optional: status line
        return "Ready"

    def footer(self) -> str:                      # optional: key hints
        return "Esc Back  Q Quit"

    def item_count(self) -> int:                  # optional: selectable rows
        return 0

    def select(self, index: int) -> None:         # optional: Enter
        pass

    def refresh(self) -> None:                    # optional: R
        pass


def create_screen(ctx: PluginContext) -> MyScreen:
    return MyScreen(ctx)
```

Optional since v0.21:

- `handle_key(key: str, character: str | None) -> bool` — called for every
  key while the plugin is open. Return `True` to consume it; the Runtime then
  skips its own shortcut (so text entry can use `q`, `r`, Enter, and Esc).
- `selection() -> int | None` — after `select` or `handle_key`, the Runtime
  adopts the returned selected row (for plugins that change pages).

`PluginContext.user_dir(name)` returns the operator data folder for the
plugin (for example `comms/`), beside `journal/` and `inventory/`.

# Search Hook

Since v0.23 a plugin may join Universal Search by declaring:

```yaml
search: plugin.py:search
```

```python
def search(ctx: PluginContext, query: str) -> list[dict]:
    # each result: title, path (file to open), optional source, preview, line
    return [{"title": "Poison Control", "path": "comms/contacts.yaml",
             "source": "Contacts", "preview": "1-800-222-1222"}]
```

The Runtime calls it for unfiltered queries only (`pack:`, `tag:` and other
filters stay Knowledge-only). Results show as `<Plugin>/<source>: <title>` and
open the given file in the document viewer. A failing search is logged and
skipped. Search imports the plugin module (once per run) even if its screen was
never opened.

# Plugin Kit

Most plugins should build on `aegis/plugin_kit.py` instead of implementing the
protocol by hand. A factory returns `PageStack(root_page)`:

- `MenuPage(title, [MenuItem(label, open)], intro="")`
- `ListPage(title, load)` — `load()` returns `[(label, open)]`, re-run when the
  page is shown again.
- `TextPage(title, text)` — wrapped, scrollable text.
- `FormPage(title, [FormField(...)], on_submit)` — one field at a time; Enter
  moves on, the last field submits; Esc cancels (single-line) or finishes
  (multi-line note). Forms own the keyboard.

Enter pushes the page an item opens; Esc pops back; Esc on the first page
returns to the Runtime. See `plugins/communications/plugin.py`.

Runtime draws the standard header, status line, dividers, and footer around
the body, so every plugin looks like the rest of AEGIS. Keep body lines under
about 46 columns for the PiTFT; `aegis.widgets.text.wrap_text` helps.

Up/Down, Enter, Esc, /, R, and Q keep their standard meaning.

---

# Background Work (v0.27)

Slow work (scans, radio connects, downloads from USB) must not freeze the
screen. Start an `aegis.jobs.Job` and show it with `plugin_kit.JobPage`:

```python
from aegis.jobs import Job
from aegis.plugin_kit import JobPage

JobPage("Ping", Job("Pinging router", lambda job: do_work(job)).start(),
        saver=save_to_journal)
```

- The work function receives the job; long loops should check
  `job.cancel_requested`, and commands should be run with
  `aegis.nettools.run_command(..., job=job)` so Esc can kill them.
- While the job runs, the page shows elapsed time; Esc cancels.
- The result is shown as text, or as openable rows via `rows=`.
- With `saver=`, S saves the result text (for example to the Journal).
- Exceptions in the work are logged and shown as a friendly message.

The Runtime redraws a plugin every 2 seconds while its screen's optional
`is_live()` returns True (`PageStack` implements it from the top page's
`live` attribute), and once more when it turns False.

# Lifecycle and Failure Isolation

- Discovery reads manifests only. No plugin code runs at startup.
- Plugin code is imported the first time the operator opens the plugin, then
  reused for the rest of the run.
- `status: disabled` plugins are listed and never imported.
- Plugins without `entry` are metadata-only and show their description.
- Every call into plugin code is guarded, including `sys.exit()`. On failure
  the plugin is marked unavailable for the run, the traceback is written to
  `logs/aegis.log`, and the operator sees `Plugin Unavailable` with one line.

---

# Runtime Registration

Discovered plugins are registered into a read-only Runtime plugin registry.

The System screen displays a read-only summary:

```text
Plugins: N
- Diagnostics 0.1.0 (experimental)
```

With no plugins installed, the System screen shows `Plugins: 0`.

The Home menu has one Plugins entry that lists every discovered plugin.
Plugins do not add their own Home items or routes.

---

# Safety

- Plugin code is ordinary Python running inside AEGIS, with the operator's
  permissions. Install plugins only from sources you trust, the same as any
  software. Review a plugin before copying it onto a field unit.
- Discovery is offline and local. No plugin is downloaded automatically.
- Invalid or crashing plugins are contained, not fatal.
- The framework adds no boot or appliance startup changes.

---

# Non Goals

The plugin framework does not provide:

- operational capabilities beyond Diagnostics (Meshtastic, APRS, GPS, Weather,
  Maps, SDR, Winlink)
- background tasks or hardware polling outside an open plugin screen
- sandboxing of plugin code
- a plugin marketplace
- online plugin downloads
- per-plugin Home menu items

These may be defined by future sprints without weakening this contract.

End of Document.
