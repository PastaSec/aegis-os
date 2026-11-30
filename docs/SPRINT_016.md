# AEGIS OS
# Sprint 016
## Global Indexed Search

Version: v0.16.0-alpha

Status: Complete

---

# Sprint Metadata

Sprint Type:

Architecture Enhancement

Primary Components:

- AEGIS Runtime
- AEGIS Foundry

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

Low

Knowledge Pack Impact:

None

---

# Sprint Goal

Improve Runtime search performance by using Knowledge Pack indexes before reading Markdown documents.

The operator should experience identical search behavior while the Runtime performs significantly less disk I/O.

---

# Background

Sprint 015 introduced Foundry-generated:

index.json

for every Knowledge Pack.

Runtime currently consumes those indexes during pack loading.

Search, however, still opens Markdown documents whenever body content is needed.

Sprint 016 introduces a metadata-first search strategy.

---

# Objectives

Use indexed metadata for the first stage of every search.

Only read Markdown documents when metadata does not satisfy the search.

Preserve identical search results.

---

# Search Strategy

Runtime should search in this order:

1. Title
2. Tags
3. Category
4. Summary
5. Author
6. Revision

If a match is found:

Return the document immediately.

Otherwise:

Open the Markdown document.

Search the body.

Return results exactly as today.

---

# Preserve

Knowledge Navigator

Knowledge Pack Manager

Favorites

Recent Documents

Reading Position

Operator Memory

Field Document Viewer

Pack Details

Offline-first behavior

PiTFT usability

---

# Non Goals

Do not:

Change search UI

Change result ordering

Introduce databases

Introduce SQLite

Introduce cloud search

Modify Foundry import

Modify boot scripts

---

# Acceptance Criteria

Metadata-only searches require no Markdown reads.

Body searches continue working.

Search results remain identical.

Existing packs continue working.

Fallback behavior remains intact.

Operator experience remains unchanged.

PiTFT remains fully usable.

Runtime remains offline-first.

---

# Final Instruction

Improve search performance without changing operator behavior.

Knowledge Packs remain plain files.

Foundry continues generating indexes.

Runtime remains lightweight.

Prepared Together.