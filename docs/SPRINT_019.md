# AEGIS OS
# Sprint 019
## Plugin Lifecycle, Plugin Screens, and Diagnostics

Version: v0.19.0-alpha

Status: Complete

---

# Sprint Metadata

Sprint Type:

Capability Enhancement

Primary Components:

- AEGIS Runtime
- Plugin Framework
- Widget Library

Risk Level:

Medium

Backward Compatibility:

Required

Migration Required:

No

Documentation Required:

Yes

Runtime Impact:

Medium

Foundry Impact:

None

Knowledge Pack Impact:

None

---

# Sprint Goal

Let a plugin provide an interactive screen without modifying the Runtime core,
and ship the first operational plugin: Diagnostics.

---

# Background

Sprint 018 introduced plugin metadata and discovery. Plugins were listed on the
System screen but could not do anything. Phase III capabilities (GPS,
Communications, Weather, Hardware) need a way to contribute screens.

A field terminal also needs a way to answer "is this unit healthy?" without
Linux knowledge. A Raspberry Pi that boots to a blank PiTFT, has no clock, or
is undervolted should say so in plain language.

---

# Objectives

- Define the plugin screen contract (`aegis/plugin_api.py`).
- Load a plugin's `entry` lazily, only when the operator opens it.
- Isolate plugin failures: a crashing plugin shows a calm error screen, never a
  traceback, and never stops the Runtime.
- Add a Plugins capability to the Home menu.
- Ship the Diagnostics plugin with plain-language self checks.
- Fix list rendering so menus longer than the visible window scroll.
- Add an in-repository automated test suite.

---

# Plugin Screen Contract

A plugin opts in by declaring `entry` in `plugin.yaml`:

```yaml
entry: plugin.py:create_screen
```

`entry` is `<file>.py:<factory>`, relative to the plugin directory. The factory
receives a `PluginContext` and returns an object implementing:

- `render(selected: int) -> str` (required) — screen body text.
- `status() -> str` (optional) — status line under the title.
- `footer() -> str` (optional) — key hint line.
- `item_count() -> int` (optional) — selectable rows; default 0.
- `select(index: int) -> None` (optional) — Enter on a row.
- `refresh() -> None` (optional) — R key.

Runtime frames the body with the standard header, status, dividers, and footer,
so every plugin looks like the rest of AEGIS.

---

# Failure Isolation

- Plugin code is imported on first open, never at startup. Boot cannot be
  broken by a plugin.
- Every plugin call is guarded. On any exception the plugin is marked failed for
  the session and the operator sees `Plugin Unavailable` with a one-line reason.
- `status: disabled` plugins are listed but never imported.
- Plugins without `entry` remain metadata-only and show their description.

---

# Diagnostics Plugin

`plugins/diagnostics/` reports each check as `OK`, `WARN`, `FAIL`, `INFO`, or
`SKIP`:

- Knowledge packs and document count
- Pack index freshness
- Journal writable
- Operator state writable
- Disk free space
- Memory available
- CPU temperature (Pi)
- Power / undervoltage (Pi)
- PiTFT framebuffer present (Linux)
- System clock set (no RTC / no network time)
- Network address (informational; offline is normal)
- Plugins discovered
- Runtime version

Checks never raise. Non-Pi hosts report `SKIP` for Pi-only checks.

---

# List Scrolling Fix

`render_listbox` previously drew only the first 8 items. With 9 Home items the
System entry was selectable but invisible, and long packs or result lists hid
entries. The listbox now keeps a window around the selection and shows a
position line (`9/10`) when the list is longer than the window. Search results
are no longer capped at 8.

---

# Non Goals

- No boot script or systemd changes.
- No Foundry changes.
- No Knowledge Pack content changes.
- No plugin marketplace or online downloads.
- No GPS, Meshtastic, or Weather plugins yet.

---

# Acceptance Criteria

- Existing screens and navigation are unchanged apart from list scrolling.
- Plugins appears on Home; Diagnostics opens, refreshes, and shows details.
- A deliberately broken plugin cannot crash the Runtime.
- `python -m pytest` passes.
- `python -m compileall aegis tools plugins` passes.
- `python -m tools.aegis_foundry.cli validate` reports 0 errors.

---

# Verification

- `pytest`: plugin contract, failure isolation, listbox window, Diagnostics
  checks, and a headless Textual walk of every Home item. All pass.
- Compile and Foundry validation pass.
- Pending: Raspberry Pi boot and PiTFT verification by the operator.

---

Prepared Together.
