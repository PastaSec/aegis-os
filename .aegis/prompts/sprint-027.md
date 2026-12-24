# AEGIS OS
# Sprint 027
## Implementation Prompt

Read docs/STATE_OF_PROJECT.md, docs/SPRINT_027.md, docs/PLUGIN_SPEC.md,
.aegis/CONSTITUTION.md, and AGENTS.md.

Implement Sprint 027 only: background jobs and JobPage, the nettools service,
the Net Tools plugin, and the --nettools installer option.

Constraints: validate every operator-typed target; no shell; timeouts and
cancel; assessment requires per-target authorization that is logged; no
exploitation, credential attacks, or traffic interference; AEGIS never runs
as root.

Validation: compileall, Foundry validate, pytest.

Prepared Together.
