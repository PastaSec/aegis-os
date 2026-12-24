# AEGIS OS
# Sprint 026
## Release Engineering

Version: v0.26.0-alpha

Status: Complete

---

# Sprint Goal

Make AEGIS installable, updatable, recoverable, and contributable by people
other than its first builder.

# Delivered

- `scripts/install.sh`: installs packages, venv, and data folders on Raspberry
  Pi OS for any user and clone path. `--appliance` generates the boot launcher
  and systemd unit from the reference files with this clone's path and user,
  and uses the venv's Python for the splash (bare `python` is often missing on
  Raspberry Pi OS). Never edits `config.txt`. The reference files in
  `scripts/` and `systemd/` are unchanged.
- `scripts/update.sh`: fast-forward update that preserves operator data,
  including `state/operator.json` across the update that stops tracking it.
- `aegis/backup.py` plus Setup > Backup to USB / Restore from USB. Restore
  validates every archive member (known folders only, no absolute paths,
  `..`, links, or devices), writes a safety backup first, and never deletes.
- `state/operator.json` is no longer tracked (it was git-ignored but tracked,
  so every `git pull` on a unit conflicted with the operator's favorites).
- GitHub Actions: compile, Foundry validate, pytest, and shell syntax on
  Python 3.11 (Bookworm) and 3.13 (Trixie).
- README rewritten to describe what ships today; CONTRIBUTING, SECURITY,
  CODE_OF_CONDUCT added; ROADMAP updated.
- Medical pack: "Read First: Not Medical Advice" document and a disclaimer on
  the bleeding reference.

# Non Goals

- License: a decision for the project owner (code and content licenses).
- Release image (a flashable SD image): needs image build tooling (pi-gen).
- Changes to the reference boot scripts.

# Verification

- `pytest`: 107 tests, including malicious backup archives (path traversal,
  absolute paths, foreign folders, symlinks, hard links) refused before any
  change, restore keeping unit-only files, and the Setup backup flow.
- `bash -n` on all scripts; the generated launcher and unit were checked for a
  non-default user and path.

---

Prepared Together.
