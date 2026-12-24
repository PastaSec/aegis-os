# AEGIS OS
# Sprint 021
## Implementation Prompt

Read docs/STATE_OF_PROJECT.md, docs/SPRINT_021.md, docs/PLUGIN_SPEC.md,
.aegis/CONSTITUTION.md, and AGENTS.md.

Implement Sprint 021 only: the Communications Capability as a plugin, plus the
plugin contract additions it needs (capability routing, handle_key,
selection, user_dir, plugin_kit).

Constraints: offline only; plain files under comms/; no Runtime core changes
beyond generic plugin support; keyboard text never triggers shortcuts;
frequency data must carry license notes and a transmit notice.

Validation: compileall, Foundry validate, pytest.

Prepared Together.
