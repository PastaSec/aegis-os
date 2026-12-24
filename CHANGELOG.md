# Changelog

All notable changes to AEGIS OS. Versions follow the `VERSION` file.
Sprint documents in `docs/SPRINT_*.md` hold full detail.

## v0.27.0-alpha — Net Tools (Sprint 027)

### Added
- Net Tools plugin: network status, Wi-Fi and Bluetooth survey, USB devices, ping, traceroute, DNS, port check, subnet calculator, and authorized assessment (host discovery, port and service scans, security check, TLS and HTTP header checks, packet capture).
- `aegis/jobs.py` and `plugin_kit.JobPage` for background work; the Runtime redraws live plugin pages.
- `scripts/install.sh --nettools`.
- Licensed under GPL-3.0-or-later (`LICENSE`).
- `hardware/wrist-terminal/`: parametric 3D-printable forearm enclosure (Pi 3 + PiTFT, knob, buttons, status light, battery cradle). Draft, not yet test-printed.

## v0.26.0-alpha — Release Engineering (Sprint 026)

### Added
- `scripts/install.sh` and `scripts/update.sh`.
- Backup and restore to USB (Setup plugin).
- GitHub Actions CI; CONTRIBUTING, SECURITY, CODE_OF_CONDUCT.
- Medical pack "Read First: Not Medical Advice".

### Changed
- README describes current capabilities.
- `state/operator.json` is no longer tracked by git (update.sh preserves it).

## v0.25.0-alpha — Community Edition (Sprint 025)

### Added
- Community profiles: Family, CERT, ARES / Ham, SAR, Vehicle (`profiles/*.yaml`), reorder Home and create starter folders.
- Setup plugin: unit name, profile chooser, install Knowledge Packs from USB.
- System screen shows unit name and profile.

## v0.24.0-alpha — Meshtastic Radio Plugin (Sprint 024)

### Added
- Meshtastic plugin: LoRa mesh messaging that sends the outgoing queue and logs received texts; `pip install -e ".[radio]"`.
- Shared message service `aegis/messages.py`.

## v0.23.0-alpha — Search Everywhere and Hardware (Sprint 023)

### Added
- Universal Search includes Communications contacts and messages and Navigation waypoints (plugin `search` hook).
- Battery and free-storage on the Hardware screen; Diagnostics battery check.
- `docs/HARDWARE_GUIDE.md`: reference build, PiTFT buttons as arrow keys, RTC, GPS, Meshtastic, power.

## v0.22.0-alpha — Navigation Capability (Sprint 022)

### Added
- Navigation Capability: convert coordinates between decimal, DMS, DDM, UTM, and MGRS; distance and bearing between coordinates, waypoints, or the GPS position; waypoints; GPX track summaries and waypoint import; live GPS via gpsd.
- `aegis/geo.py` offline geodesy service.

## v0.21.0-alpha — Communications Capability (Sprint 021)

### Added
- Communications Capability: emergency contacts, frequency reference (NOAA, FRS/GMRS, MURS, CB, Marine, amateur, Meshtastic, aviation guard) with license notes, message board with outgoing queue.
- Plugin contract: `capability` routing from Home, `handle_key`, `selection`, `PluginContext.user_dir`.
- `aegis/plugin_kit.py`: page stack, menus, lists, text pages, forms for plugin authors.

## v0.20.0-alpha — Field Data Entry (Sprint 020)

### Added
- Write Field Journal entries from the keyboard (`+ New Entry`); timestamped Markdown files.
- Edit Inventory Quantity, Location, Status, and Expires in place; `+ New Item`.
- Expired / expiring-soon markers in Inventory lists.

### Fixed
- Typing `[` in Search could crash the screen with a markup error.

## v0.19.0-alpha — Plugin Screens and Diagnostics (Sprint 019)

### Added
- Plugin screens: a plugin may declare `entry: plugin.py:create_screen`. Runtime
  loads it only when opened and guards every call; failures show
  `Plugin Unavailable` and are logged to `logs/aegis.log`.
- Home > Plugins capability listing installed plugins.
- Diagnostics plugin: storage, memory, temperature, power/throttling, PiTFT
  framebuffer, clock, network, Knowledge Packs, and index freshness checks.
- `aegis/plugin_api.py` public plugin contract; `aegis/log.py` technical log.
- In-repository test suite (`tests/`, `pip install -e ".[dev]"`, `pytest`).

### Fixed
- Lists longer than 8 rows hid entries; System was invisible on Home. Lists now
  scroll and show a position line.
- Typing `q` in Search quit AEGIS, and `r` refreshed mid-query.
- Enter in Search opened the first result instead of showing the results list.
- Search results were capped at 8.
- Home showed `STATUS DEGRADED` on machines without a Pi power sensor.

## v0.18.1-alpha — Stabilization (Sprint 018.1)
- Unique plugin ids; `VERSION` is the single version source; Runtime loads
  documents missing from a stale `index.json`.

## v0.18.0-alpha — Plugin Framework (Sprint 018)
- Plugin metadata, `plugin.yaml` discovery, read-only System screen registry.

## v0.17.0-alpha and earlier
- Sprint 017: Knowledge search filters (`pack:`, `tag:`, `title:`, `body:`, `meta:`).
- Sprint 016: metadata-first indexed search.
- Sprint 015: Foundry-generated Knowledge Pack indexes.
- Sprint 012–014: recursive pack loading, Knowledge Navigator, Pack Manager.
- Sprint 007–011.5: AEGIS Foundry, ingestion pipeline, PDF import, FEMA pack.
- Sprint 005–006: Knowledge metadata, Operator Memory (recent, favorites, positions).
- Sprint 001–004: modular architecture, themes, widgets, Field Document Viewer.
- v0.1.0-alpha: appliance alpha with PiTFT support, boot splash, and autostart.
