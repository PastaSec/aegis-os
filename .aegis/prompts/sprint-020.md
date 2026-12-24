# AEGIS OS
# Sprint 020
## Implementation Prompt

Read docs/PROJECT_INDEX.md, docs/STATE_OF_PROJECT.md, docs/SPRINT_020.md,
.aegis/CONSTITUTION.md, and AGENTS.md.

Implement Sprint 020 only: keyboard entry for Field Journal entries and
Inventory fields, stored as plain Markdown.

Constraints:

- No new global navigation keys; use list rows and per-screen key hints.
- Text screens must own every key (`event.prevent_default()`), so typing `q`
  never quits.
- Preserve existing files; edit fields in place and keep notes.
- Tests must use temporary copies of journal/ and inventory/.

Validation: compileall, Foundry validate, pytest.

Prepared Together.
