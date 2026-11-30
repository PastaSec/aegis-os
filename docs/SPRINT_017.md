# AEGIS OS
# Sprint 017
## Knowledge Search Filters

Version: v0.17.0-alpha

Status: Complete

---

# Sprint Metadata

Sprint Type:

Runtime Enhancement

Primary Components:

- AEGIS Runtime
- Knowledge Search

Risk Level:

Low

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

Improve Runtime search by adding simple keyboard-driven filters while preserving the existing search experience.

---

# Objectives

Allow operators to narrow search results by scope.

Keep search fast.

Preserve indexed metadata-first behavior.

Preserve existing search results when no filter is active.

---

# Filters

Support simple search prefixes:

```text
pack:fema generator
tag:power outage
title:evacuation
body:generator
meta:fema
```

Optional whitespace after a prefix is ignored (`tag: power` equals `tag:power`).

---

# Filter Semantics

- `pack:<id> <term>` — restrict to a single Knowledge Pack (matched on pack id
  or pack name), then run the normal metadata-first, body-fallback search for
  `<term>` within that pack.
- `pack:<id>` with no term — browse: list the documents in that pack.
- `tag:<term>` — match `<term>` against document tags only.
- `title:<term>` — match `<term>` against the document title only.
- `meta:<term>` — match against document metadata only (title, tags, author,
  revision, summary); the Markdown body is never read.
- `body:<term>` — match against the Markdown body only.

Filters reduce the candidate set only. Result ordering is unchanged.

Knowledge filters are scoped to Knowledge Packs. Journal and Inventory are
searched only when no filter is active.

---

# Parser Strategy

Only a single leading `prefix:` is parsed. The prefix must be one of the
recognized filters (`pack`, `tag`, `title`, `body`, `meta`).

Any other input is treated as a literal search, so ordinary queries that contain
a colon (for example `http://example`) continue to behave exactly as before.

---

# Invalid Filter Behavior

- Unknown prefix — treated as a literal search (existing behavior).
- `pack:` with an unknown or empty id — returns no results, calmly.
- A recognized field filter with an empty term — returns no results.

Invalid filters never raise errors or expose tracebacks.

---

# Preserve

Knowledge Navigator

Knowledge Pack Manager

Search

Favorites

Recent Documents

Reading Position

Field Document Viewer

Pack Details

Operator Memory

Indexed metadata-first search

Offline-first behavior

PiTFT usability

---

# Non Goals

Do not:

Redesign the Search UI

Change result ordering

Introduce databases

Introduce SQLite

Introduce cloud search

Combine multiple filters in one query

Modify Foundry

Modify boot scripts

---

# Acceptance Criteria

Searches without a filter return identical results.

Each filter narrows results as described.

Metadata filters perform no Markdown reads.

Body filters continue reading document bodies.

Unknown prefixes remain literal searches.

Result ordering is preserved.

Existing Knowledge Packs continue working.

PiTFT remains fully usable.

Runtime remains offline-first.

---

# Final Instruction

Improve search precision without changing the operator experience.

Knowledge Packs remain plain files.

Runtime remains fast, predictable, and lightweight.

Prepared Together.