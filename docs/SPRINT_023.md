# AEGIS OS
# Sprint 023
## Search Everywhere and Hardware Platform

Version: v0.23.0-alpha

Status: Complete

---

# Sprint Metadata

Sprint Type: Capability Enhancement

Primary Components: Search, Plugin Framework, Hardware, Diagnostics, docs

Risk Level: Low

Backward Compatibility: Required

Foundry Impact: None

Knowledge Pack Impact: None

---

# Sprint Goal

Make every capability searchable ("Everything Searchable"), add battery and
storage awareness, and document how to build and extend the hardware.

---

# Delivered

- Plugin search hook (`search: plugin.py:search`). Universal Search now
  includes Communications contacts and messages and Navigation waypoints.
  Filtered searches remain Knowledge-only. Failing plugin searches are logged
  and skipped.
- Plugin host refactor: one guarded importer shared by `entry` and `search`,
  reusing an already-loaded plugin module.
- Hardware screen: battery row and free storage. `monitor.battery_status()`
  reads psutil or Linux `/sys/class/power_supply` (UPS HATs).
- Diagnostics: Battery check (low/empty warnings unless charging).
- `docs/HARDWARE_GUIDE.md`: reference build, PiTFT buttons as arrow keys via
  the stock `gpio-key` overlay (no code), DS3231 clock, GPS with gpsd,
  Meshtastic radio options, power, add-ons, and how to verify a build.
- pytest `faulthandler_timeout` so a hung UI or socket test prints a stack.

---

# Non Goals

- No automatic changes to `config.txt` or system services.
- No Meshtastic code yet (next sprint).

---

# Verification

- `pytest`: 81 tests, including plugin search results in a headless Universal
  Search, filtered-search isolation, failing-search containment, and battery
  rows.
- Compile and Foundry validation pass.
- Pending: Raspberry Pi and PiTFT verification.

---

Prepared Together.
