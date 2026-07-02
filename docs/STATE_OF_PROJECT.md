# AEGIS OS
# State of the Project

Version: v0.15.0-alpha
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
- Sprint 018: Plugin Framework (metadata/discovery only; read-only System registry; no operational plugins). **Current.**

---

# Current Sprint — Sprint 018

Goal: Introduce a lightweight plugin framework so future operational
capabilities can be added without modifying the Runtime core.

Outcome: Runtime discovers plugins under `plugins/` via a `plugin.yaml` manifest,
validates their metadata, and registers them in a read-only registry surfaced on
the System screen (`Plugins: N`). No plugin code is executed, no operational
plugins ship, and the Home menu, router, and all existing capabilities are
unchanged. Broken or malformed plugins are skipped and never break startup; an
empty `plugins/` directory shows `Plugins: 0`.

Prior sprint (017): a leading `pack:`/`tag:`/`title:`/`body:`/`meta:` prefix
narrows Knowledge search, while unfiltered search is unchanged.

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
