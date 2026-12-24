# AEGIS OS
# Sprint 024
## Implementation Prompt

Read docs/STATE_OF_PROJECT.md, docs/SPRINT_024.md, docs/PLUGIN_SPEC.md,
docs/HARDWARE_GUIDE.md, .aegis/CONSTITUTION.md, and AGENTS.md.

Implement Sprint 024 only: a shared message service and a Meshtastic plugin
that sends the Communications queue and logs received texts.

Constraints: the meshtastic package stays optional; radio access goes through
one adapter so tests use a fake radio; never block the UI for long; failed
sends stay queued.

Validation: compileall, Foundry validate, pytest.

Prepared Together.
