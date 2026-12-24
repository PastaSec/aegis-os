# AEGIS OS
# Sprint 022
## Implementation Prompt

Read docs/STATE_OF_PROJECT.md, docs/SPRINT_022.md, docs/PLUGIN_SPEC.md,
.aegis/CONSTITUTION.md, and AGENTS.md.

Implement Sprint 022 only: the Navigation Capability as a plugin backed by a
pure-Python geo service (`aegis/geo.py`).

Constraints: offline; no new runtime dependencies; validate geodesy against an
independent library; GPS through gpsd only and optional; plain files under
nav/; no boot changes.

Validation: compileall, Foundry validate, pytest.

Prepared Together.
