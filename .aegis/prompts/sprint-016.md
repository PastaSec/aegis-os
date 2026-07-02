# AEGIS OS
# Sprint 016
## Implementation Prompt

Read:

1. docs/PROJECT_INDEX.md
2. docs/STATE_OF_PROJECT.md
3. docs/SPRINT_016.md
4. .aegis/CONSTITUTION.md
5. AGENTS.md
6. CODEX.md

Study the repository.

Implement Sprint 016 only.

---

# Goal

Improve Runtime search performance by using Knowledge Pack indexes before reading Markdown documents.

Maintain identical search results and operator experience.

---

# Before Modifying Any Files

Inspect:

- Search implementation
- Knowledge loading
- Knowledge Pack index model
- Operator Memory
- Knowledge Navigator
- Pack Details

Present an implementation plan only.

Do not modify files until implementation is explicitly approved.

---

# Implementation Plan Must Include

- Current search flow
- Current Runtime index loading
- Metadata-first search strategy
- Markdown fallback strategy
- Search result compatibility
- Operator Memory impact
- Rollback plan
- Testing strategy

---

# Constraints

Preserve:

- Search behavior
- Result ordering
- Favorites
- Recent Documents
- Reading Position
- Pack Details
- Knowledge Navigator
- PiTFT usability

Do not introduce:

- SQLite
- databases
- cloud search
- boot changes

Do not modify:

- Foundry import
- boot scripts

Do not commit automatically.

Stop after presenting the implementation plan.