# AEGIS OS
# Sprint 025
## Community Edition: Profiles and USB Packs

Version: v0.25.0-alpha

Status: Complete

---

# Sprint Metadata

Sprint Type: Capability

Primary Components: Settings service, Setup plugin, Home, System

Risk Level: Medium

Backward Compatibility: Required (default Home order unchanged without a profile)

Foundry Impact: None (Foundry packs install unchanged)

Knowledge Pack Impact: None

---

# Sprint Goal

Let communities tailor AEGIS without modifying code (roadmap v0.8 Community
Edition): role profiles, a unit name, and installing Knowledge Packs from a
USB drive in the field.

---

# Delivered

- `aegis/settings.py`: `state/settings.yaml` (unit name, active profile;
  git-ignored) and `profiles/*.yaml`.
- Profiles shipped: Family / Household, CERT Team, ARES / Ham Radio, Search
  and Rescue, Vehicle Kit. A profile reorders Home and creates starter
  Journal and Inventory categories. Profiles can never remove a Home item;
  unlisted items keep their default place. `profiles/README.md` explains how
  to write and share one.
- `plugins/setup/`: Unit Name, Profile (details, Apply), Install Packs from
  USB, USB Help.
- USB install: scans `/media`, `/mnt`, `/run/media` for `aegis-packs/<pack>/`
  with a valid `manifest.yaml` (safe id) and `docs/`. Copies content files
  only (Markdown, text, YAML, JSON, images); scripts and symlinks are skipped.
  An existing pack is moved to `state/pack-backups/<id>-<time>` first.
- System screen shows unit name and profile.

---

# Non Goals

- Localization: translating the interface needs every screen's text moved
  into a string table. Deferred to a dedicated sprint so it can be done
  completely rather than partially.
- Online pack repository or downloads (offline-first; USB is the transport).
- Deleting packs from the Runtime.

---

# Verification

- `pytest`: 98 tests, including profile validation (every shipped profile
  names only real Home items), never-drop ordering, settings round trip,
  starter folders, Home reordering in the running app, USB discovery,
  content-only copy with backup, an installed pack loading in Runtime, and
  rejection of unsafe pack ids.
- Compile and Foundry validation pass.
- Note: on this Windows development PC, Python's asyncio occasionally hangs
  creating its event loop (loopback socket); tests pass on re-run. The code
  path is Windows-only and not used on the Raspberry Pi.

---

Prepared Together.
