# AEGIS OS
# State of the Project

Version: v0.27.0-alpha
Status: Living Document

---

# Purpose

This document records the current implementation status of AEGIS OS so that
engineers and AI agents can understand what exists before proposing changes.

It is updated as part of each sprint, per the Documentation Lifecycle in
`.aegis/CONSTITUTION.md`.

---

# Snapshot

- Runtime: modular screen architecture, keyboard-first, PiTFT-readable, offline-first.
- Foundry: desktop-side import, metadata generation, validation, and index generation.
- Knowledge Packs: plain-file, metadata-enabled, versioned, with optional `index.json`.

Bootable: yes. Offline-first: yes. Cloud dependencies: none.

---

# Delivered Capabilities

## Runtime

- Modular architecture: `core/`, `screens/`, `widgets/`, `models/`, `themes/`, services.
- Home, Knowledge, Journal, Inventory, Hardware, System screens.
- Universal Search across Knowledge, Journal, and Inventory.
- Knowledge metadata front matter (title, tags, author, revision, summary).
- Field Document Viewer with scrolling and reading position.
- Operator Memory: Recent Documents, Favorites, Reading Position.
- Recursive Knowledge Pack loading (`docs/**/*.md`).
- Knowledge Navigator for nested pack folders.
- Knowledge Pack Manager: Pack Details screen between Pack List and Navigator.
- Knowledge Pack Index consumption with graceful fallback (Sprint 015).
- Metadata-first search: indexed metadata is searched before Markdown bodies are read (Sprint 016).
- Knowledge search filters: `pack:`, `tag:`, `title:`, `body:`, `meta:` prefixes narrow results (Sprint 017).
- Plugin framework: metadata model, `plugin.yaml` discovery, and a read-only System-screen registry (Sprint 018).
- Plugin screens: lazy, guarded `entry` loading; Home > Plugins capability; failures logged to `logs/aegis.log`, never shown as tracebacks (Sprint 019).
- Diagnostics plugin: plain-language checks for packs, indexes, storage, memory, temperature, power, PiTFT, clock, and network (Sprint 019).
- Scrolling lists: menus longer than 8 rows scroll with a position line (Sprint 019).
- Automated test suite in `tests/` (pytest, includes a headless Runtime walk) (Sprint 019).
- Field Journal entry creation from the keyboard; titles from first heading (Sprint 020).
- Inventory field editing (Quantity, Location, Status, Expires), new items, expiry markers (Sprint 020).
- Communications Capability (plugin): emergency contacts, US frequency reference with license notes, message board with outgoing queue (Sprint 021).
- Plugin kit (`aegis/plugin_kit.py`), capability routing from Home, plugin key handling (Sprint 021).
- Navigation Capability (plugin): coordinate conversion (decimal, DMS, DDM, UTM, MGRS), distance and bearing, waypoints, GPX files, live GPS via gpsd (Sprint 022).
- `aegis/geo.py` offline WGS84 geodesy service, validated against pyproj (Sprint 022).
- Universal Search includes plugin data (contacts, messages, waypoints) via the plugin search hook (Sprint 023).
- Battery and free-storage readings on Hardware and in Diagnostics; `docs/HARDWARE_GUIDE.md` (Sprint 023).
- Meshtastic plugin: sends the Communications queue over LoRa mesh and logs received texts; optional `.[radio]` install (Sprint 024).
- `aegis/messages.py` shared message board and outgoing queue service (Sprint 024).
- Community profiles reorder Home and create starter folders; unit name; Setup plugin (Sprint 025).
- Install Knowledge Packs from USB (content files only, previous version backed up) (Sprint 025).
- Backup and restore operator data to USB with validated, non-destructive restore (Sprint 026).
- Install script (any user/path, optional boot appliance) and data-preserving update script; CI on Python 3.11 and 3.13 (Sprint 026).
- Net Tools plugin: network diagnostics and authorized security assessment with per-target confirmation and Journal export (Sprint 027).
- Background jobs and JobPage: plugins run slow work without freezing the screen; Esc cancels (Sprint 027).

## Foundry

- CLI: `list-packs`, `inspect-pack`, `validate`, `import-folder`, `generate-index`.
- Import of `.md`, `.markdown`, `.txt`, and optional `.pdf` text extraction.
- Manifest generation and front matter normalization.
- Knowledge Pack structure validation (warnings non-fatal).
- `index.json` generation and verification (Sprint 015).

## Knowledge Packs

- Deployed packs: `fema`, `florida`, `linux`, `medical`.
- Manifest contract with required and optional metadata fields.
- Optional Foundry-generated `index.json` for scalable discovery.

---

# Sprint History

- Sprint 001–004: architecture foundation, widget framework, Field Document Viewer.
- Sprint 005–006: Knowledge Engine metadata, Operator Memory.
- Sprint 007–011.5: Foundry foundation, ingestion pipeline, PDF ingestion, curated FEMA pack, frozen platform specs.
- Sprint 012: recursive Knowledge Pack loading.
- Sprint 013: Knowledge Navigator for nested packs.
- Sprint 014: Knowledge Pack Manager (Pack Details).
- Sprint 015: Knowledge Pack Index (Foundry-generated `index.json`, Runtime consumption + fallback).
- Sprint 016: Global Indexed Search (metadata-first search, deferred Markdown reads, identical results).
- Sprint 017: Knowledge Search Filters (`pack:`/`tag:`/`title:`/`body:`/`meta:` prefixes; unfiltered search unchanged).
- Sprint 018: Plugin Framework (metadata/discovery only; read-only System registry; no operational plugins).
- Sprint 018.1: Stabilization (unique plugin ids, `VERSION` as single version source, stale-index guard, doc status cleanup).
- Sprint 019: Plugin screens and Diagnostics; list scrolling and search key fixes; in-repo test suite.

- Sprint 020: Field data entry (journal entries, inventory fields, expiry markers).

- Sprint 021: Communications Capability plugin (contacts, frequency reference, message board and queue); plugin kit and capability routing.

- Sprint 022: Navigation Capability plugin (coordinates, UTM/MGRS, distance/bearing, waypoints, GPX, gpsd GPS); `aegis/geo.py`.

- Sprint 023: Search Everywhere (plugin search hook) and Hardware Platform (battery, storage, Hardware Guide).

- Sprint 024: Meshtastic plugin (LoRa mesh: send queue, log received) and shared `aegis/messages.py`.

- Sprint 025: Community Edition: profiles (Family, CERT, ARES, SAR, Vehicle), unit name, USB Knowledge Pack install (Setup plugin).

- Sprint 026: Release engineering: install/update scripts, USB backup and restore, CI, README and community documents.

- Sprint 027: Net Tools: network status, Wi-Fi/Bluetooth/USB survey, ping/trace/DNS/ports, authorized assessment (discovery, scans, security check, TLS/HTTP, capture); background jobs. **Current.**

---

# Current Sprint — Sprint 027

Goal: a field network toolkit for networks the operator owns or is authorized to test.

Outcome: Plugins > Net Tools: Network (status, Wi-Fi survey, Bluetooth, USB devices), Net Tools (ping, traceroute, DNS, port check, subnet calculator), Security Assessment (host discovery, port/service scan, security check with plain-language findings, TLS and HTTP header checks, packet capture). Assessment asks for YES per target and logs it. `install.sh --nettools` installs the programs and grants capabilities to nmap/tcpdump only. New reusable `aegis/jobs.py` and `plugin_kit.JobPage`.

Prior sprint (026): Release Engineering.

---

# Known Constraints

- Runtime performs no heavy ingestion, OCR, PDF parsing, or AI work in the field.
- No SQLite, databases, cloud services, or boot-script changes.
- Pi-specific hardware fields may show `n/a` when developing on Windows.

# Major Milestones

## Phase I — Runtime Foundation

Status: Complete

Completed through early architecture, screen routing, themes, widgets, Field Document Viewer, Operator Memory, and stable appliance behavior.

## Phase II — Knowledge Platform

Status: Complete as of v0.17.0-alpha

Completed:

- Knowledge Packs
- AEGIS Foundry
- TXT / Markdown / PDF ingestion
- Pack validation
- Pack specifications
- Recursive Knowledge loading
- Knowledge Navigator
- Knowledge Pack Manager
- Pack indexes
- Indexed search
- Search filters

## Phase III — Operational Capabilities

Status: Beginning with Sprint 018

Focus:

- Plugin Framework
- Communications
- GPS
- Weather
- Maps
- Radio integrations
