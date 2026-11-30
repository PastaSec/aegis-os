# AEGIS OS
# Plugin Specification

Version: v0.18.0-alpha
Status: Platform Contract

---

# Purpose

This document defines the AEGIS Runtime plugin contract.

Plugins let future operational capabilities be added without modifying the
Runtime core. Sprint 018 introduces the plugin framework: metadata, discovery,
and read-only registration only.

Runtime does not execute plugin code in this contract. Plugins are described by
metadata and discovered at startup.

---

# Plugin Layout

Each plugin is a self-contained directory under `plugins/`:

```text
plugins/
└── <plugin-id>/
    └── plugin.yaml
```

Future plugin capabilities may add screens, actions, assets, and lifecycle
hooks. Those are not part of the current contract and are not loaded or executed
by the Runtime today.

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
entry: ""
```

Allowed `status` values:

- `experimental`
- `available`
- `disabled`

`entry` is reserved for a future code entrypoint. It is not loaded or executed
in this contract.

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

# Runtime Registration

Discovered plugins are registered into a read-only Runtime plugin registry.

The System screen displays a read-only summary:

```text
Plugins: N
- Diagnostics 0.1.0 (experimental)
```

With no plugins installed, the System screen shows `Plugins: 0`.

Plugins are not added to the Home menu and do not introduce new routes in this
contract.

---

# Safety

- No plugin Python code is imported or executed.
- Discovery is offline and local.
- Invalid plugins are ignored, not fatal.
- The framework adds no boot, appliance startup, or router changes.

---

# Non Goals

The plugin framework does not provide:

- operational capabilities (Meshtastic, APRS, GPS, Weather, Maps, SDR, Winlink)
- plugin code execution
- a plugin marketplace
- online plugin downloads
- Home menu integration
- new interactive routes

These may be defined by future sprints without weakening this contract.

End of Document.
