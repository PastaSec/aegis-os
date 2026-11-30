# AEGIS OS
# Sprint 018.1
## Stabilization

Version: v0.18.1-alpha

Status: Complete

---

# Sprint Metadata

Sprint Type:

Stabilization

Primary Components:

- AEGIS Runtime
- Plugin Framework
- Documentation

Risk Level:

Low

Backward Compatibility:

Required

Migration Required:

No

Runtime Impact:

Low

Foundry Impact:

None

Knowledge Pack Impact:

None

---

# Sprint Goal

Fix defects found in a post-Sprint 018 QA pass and align versioning and sprint
documentation before Phase III operational plugins begin.

---

# Findings and Fixes

## Duplicate plugin ids

Finding: two plugin directories declaring the same `id` were both registered.

Fix: `discover_plugins()` keeps the first plugin per id (case-insensitive) in
directory order and skips later duplicates. Discovery still never raises.
Documented in `docs/PLUGIN_SPEC.md`.

## Hardcoded System screen version

Finding: the System screen displayed `AEGIS OS v0.3.0-alpha` regardless of the
release.

Fix: `aegis/version.py` reads the repository `VERSION` file, which is now the
single source of truth. A missing or unreadable file shows `unknown`.

## Stale index hid documents

Finding: a Markdown document added after `index.json` was generated was
invisible to Runtime until the index was regenerated. Foundry `validate` warned,
but the operator saw nothing.

Fix: when an index is used, Runtime also lists `docs/**/*.md` paths and loads
any document missing from the index. Only paths are listed; front matter is read
only for the missing documents, so up-to-date indexed packs keep their startup
performance. Documented in `docs/RUNTIME_SPEC.md`.

## Version and status drift

- `VERSION` set to `v0.18.1-alpha`; `pyproject.toml` set to `0.18.1a0` (PEP 440).
- `docs/STATE_OF_PROJECT.md` version corrected.
- `docs/SPRINT_015.md` through `docs/SPRINT_018.md` marked Complete.

---

# Non Goals

- No new capabilities or operational plugins.
- No boot script changes.
- No Foundry behavior changes.
- No Knowledge Pack content changes.
- No git tag; tagging follows PiTFT verification.

---

# Verification

- `python -m compileall aegis tools` passes.
- `python -m tools.aegis_foundry.cli validate`: 0 errors, 0 warnings.
- QA suite (40 checks): index/scan equivalence for all packs, metadata-first
  search parity, search filters, plugin discovery edge cases including
  duplicate ids, System screen version, stale-index visibility. All pass.
- Headless Textual run: boot, every Home menu item opened and closed, filtered
  search reaches results.
- Pending: Raspberry Pi boot and PiTFT verification by the operator.

---

Prepared Together.
