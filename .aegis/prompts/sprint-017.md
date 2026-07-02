
## `.aegis/prompts/sprint-017.md`

```markdown
# AEGIS OS
# Sprint 017
## Implementation Prompt

Read:

1. docs/PROJECT_INDEX.md
2. docs/STATE_OF_PROJECT.md
3. docs/SPRINT_017.md
4. .aegis/CONSTITUTION.md
5. AGENTS.md
6. CODEX.md

Study the repository.

Implement Sprint 017 only.

---

# Goal

Add simple search filters to Runtime search using lightweight prefixes.

Before modifying files, present an implementation plan only.

---

# Plan Must Include

- current search flow
- proposed filter syntax
- parser strategy
- metadata/body behavior
- invalid filter behavior
- Search UI impact
- rollback plan
- testing strategy

---

# Constraints

Preserve existing search behavior when no filter is used.

Do not redesign the UI.

Do not add databases.

Do not modify Foundry.

Do not modify boot scripts.

Do not commit automatically.

Stop after presenting the implementation plan.