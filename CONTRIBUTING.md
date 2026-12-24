# Contributing to AEGIS OS

Thank you for helping. AEGIS is an offline-first field terminal for knowledge,
communications, and community resilience. The measure of a contribution is
whether it helps someone with no Internet find what they need.

## Ways to help

- **Knowledge Packs**: curated, sourced, plain-Markdown content (see
  `docs/KNOWLEDGE_PACK_SPEC.md` and `tools/aegis_foundry/README.md`).
- **Profiles**: a `profiles/*.yaml` for your community or role.
- **Plugins**: new capabilities without touching the core (see
  `docs/PLUGIN_SPEC.md`; `plugins/communications/` is a good example).
- **Hardware notes**: builds, enclosures, and tested parts for
  `docs/HARDWARE_GUIDE.md`.
- **Field reports**: what worked and what did not in a real exercise.

## Ground rules

Read `.aegis/CONSTITUTION.md` and `AGENTS.md` first. In short:

- Offline first. No cloud services, telemetry, or accounts.
- Keyboard first. Every screen supports Up, Down, Enter, Esc, `/`, R, Q.
- Plain files. Operator data stays readable Markdown and YAML.
- Readable on a 320x240 PiTFT: keep lines under about 46 columns.
- Never show a Python traceback to an operator; log it (`aegis/log.py`).
- Heavy processing (PDF, OCR, AI) belongs in Foundry, not the Runtime.
- Main must always boot.

## Development setup

```text
git clone https://github.com/PastaSec/aegis-os.git
cd aegis-os
python -m venv .venv
.venv/bin/pip install -e ".[dev,foundry-pdf]"     # Windows: .venv\Scripts\pip
.venv/bin/aegis                                    # run the Runtime
```

Pi-only readings (temperature, power, PiTFT) show `n/a` or SKIP on a desktop.

## Before you open a pull request

```text
python -m compileall -q aegis tools plugins tests
python -m tools.aegis_foundry.cli validate
python -m pytest
```

All three must pass; GitHub Actions runs them on Python 3.11 and 3.13.
Add tests for new behavior. Tests must not modify real operator data
(`tests/conftest.py` redirects it).

Larger changes follow the sprint process: a `docs/SPRINT_NNN.md`, an
implementation plan, then code, tests, and updates to
`docs/STATE_OF_PROJECT.md` and `CHANGELOG.md`.

## Content accuracy

Safety-relevant content (medical, frequencies, procedures) must cite a source,
note its limits, and be reviewed by someone qualified where possible. Mark
uncertainty plainly; never guess.

## License

AEGIS OS is licensed under GPL-3.0-or-later (`LICENSE`). By contributing,
you agree that your contribution is licensed the same way. Only contribute
content you have the right to share, and cite its source.

## Security

See `SECURITY.md`. Plugins are code: review any plugin before installing it.
