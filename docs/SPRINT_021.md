# AEGIS OS
# Sprint 021
## Communications Capability

Version: v0.21.0-alpha

Status: Complete

---

# Sprint Metadata

Sprint Type: Capability

Primary Components: AEGIS Runtime, Plugin Framework, Communications plugin

Risk Level: Medium

Backward Compatibility: Required

Foundry Impact: None

Knowledge Pack Impact: None

---

# Sprint Goal

Replace the Communications placeholder with a working, offline Communications
Capability delivered as a plugin, and extend the plugin contract so
capabilities can be built without changing the Runtime core.

---

# Plugin Contract Additions

- `capability:` manifest field. The Home items Communications and Navigation
  open the plugin that declares that capability; without one they keep the
  placeholder screen.
- `handle_key(key, character) -> bool` (optional). Return `True` to consume a
  key; the Runtime then suppresses its own shortcut for that key.
- `selection() -> int | None` (optional). After `select` or `handle_key`, the
  Runtime adopts the returned row selection (used when a plugin changes pages).
- `PluginContext.user_dir(name)`: operator data folder beside `journal/` and
  `inventory/` (for example `comms/`).
- `aegis/plugin_kit.py`: `PageStack`, `MenuPage`, `ListPage`, `TextPage`,
  `FormPage`. Esc pops pages inside a plugin; forms own the keyboard.

---

# Communications Plugin

`plugins/communications/`:

- Emergency Contacts: `comms/contacts.yaml`, seeded with US national numbers
  (911, Poison Control, FEMA, Red Cross, 988). `+ New Contact` form.
- Frequencies: reference list shipped with the plugin (NOAA weather, FRS/GMRS
  1-22, MURS, CB 9/19, Marine 16/9/22A, amateur calling frequencies,
  Meshtastic US LongFast, aviation guard) with license notes, plus optional
  local entries in `comms/frequencies.yaml`.
- Message Board: `comms/messages/*.md` with front matter. New Message saves as
  `queued` (an outgoing queue for a future radio plugin or manual sending);
  Log Received saves as `received`; queued messages can be marked sent.

---

# Non Goals

- No radio hardware integration (Meshtastic is a later, hardware-dependent
  sprint and will consume the queue).
- Communications data is not yet part of Universal Search.
- No boot, Foundry, or Knowledge Pack changes.

---

# Verification

- `pytest`: 53 tests, including page-stack and form behavior, frequency list
  validation (every frequency parses, 22 FRS/GMRS channels, license values),
  contact and message round trips, and a headless flow from Home >
  Communications that adds a contact by keyboard.
- Compile and Foundry validation pass.
- Pending: Raspberry Pi and PiTFT verification by the operator.

---

Prepared Together.
