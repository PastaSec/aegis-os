# AEGIS OS
# Sprint 019
## Implementation Prompt

Read the following documents in order:

1. docs/PROJECT_INDEX.md
2. docs/STATE_OF_PROJECT.md
3. docs/SPRINT_019.md
4. docs/PLUGIN_SPEC.md
5. .aegis/CONSTITUTION.md
6. AGENTS.md

Implement Sprint 019 only.

---

# Goal

Let plugins provide interactive screens through a small, guarded contract, and
ship the Diagnostics plugin.

---

# Constraints

- Plugin code loads lazily, only when the operator opens the plugin.
- No plugin failure may reach the operator as a traceback or stop the Runtime.
- Keep the Navigation Standard: Up/Down, Enter, Esc, /, R, Q.
- Do not change boot scripts, systemd units, Foundry, or Knowledge Pack content.
- Keep Runtime offline-first.

---

# Deliverables

- `aegis/plugin_api.py` — `PluginContext`, `PluginScreen` protocol.
- `aegis/plugins.py` — `entry` field and guarded `PluginHost`.
- `aegis/screens/plugins.py` — plugin list, plugin, and error screens.
- Home menu `Plugins` capability and routes in `aegis/dashboard.py`.
- `plugins/diagnostics/` — manifest and checks.
- Scrolling `render_listbox`.
- `tests/` — pytest suite.
- Updated `docs/PLUGIN_SPEC.md`, `docs/STATE_OF_PROJECT.md`, `VERSION`,
  `pyproject.toml`, `.aegis/LESSONS_LEARNED.md`.

---

# Validation

```text
python -m compileall aegis tools plugins
python -m tools.aegis_foundry.cli validate
python -m pytest
```

Prepared Together.
