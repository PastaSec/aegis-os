# AEGIS OS
# Sprint 024
## Meshtastic Radio Plugin

Version: v0.24.0-alpha

Status: Complete

---

# Sprint Metadata

Sprint Type: Capability (optional hardware)

Primary Components: Messages service, Communications, Meshtastic plugin

Risk Level: Medium (hardware not yet available; built against a simulated radio)

Backward Compatibility: Required

Foundry Impact: None

Knowledge Pack Impact: None

---

# Sprint Goal

Connect the Communications outgoing queue to an off-grid LoRa mesh so field
units can exchange text messages with no cell service or Internet.

---

# Delivered

- `aegis/messages.py`: shared message board service (save, load, queue,
  status, `via`). Communications now uses it; radio plugins share it.
- `plugins/meshtastic/`:
  - Connect / Reconnect to a USB Meshtastic radio (15 s timeout instead of the
    library's 300 s, so the screen never freezes).
  - Send Queue: queued messages are broadcast oldest first and marked `sent`
    (`via: meshtastic`); failures stay queued.
  - Send Message: broadcast now, or queue automatically when offline.
  - Received texts are logged to the message board as `received`.
  - Long text is split into numbered packets of at most 200 UTF-8 bytes.
  - Setup Help for radios, flashing, and region settings.
- Optional install: `pip install -e ".[radio]"` adds the meshtastic package.
  Without it the plugin explains setup; AEGIS is otherwise unaffected.
- Library API verified against meshtastic 2.7.11 (`SerialInterface`,
  `sendText(destinationId='^all')`, `getMyNodeInfo`, `meshtastic.receive.text`
  topic; missing radio calls `sys.exit`, which the plugin host contains).

---

# Non Goals

- Direct messages to a single node, channels other than primary, and
  position sharing (candidates once hardware is in hand).
- Bluetooth or TCP connections to radios.

---

# Verification

- `pytest`: 88 tests, including packet splitting (ASCII and multi-byte),
  missing-library setup guidance, queue send order and status, failed sends
  staying queued, received-text logging, offline queueing, and live menu state.
  All radio tests use a simulated radio.
- Compile and Foundry validation pass.
- Pending: verification with a real Meshtastic radio.

---

Prepared Together.
