# AEGIS OS Lessons Learned

## Sprint 001 — Field Terminal Architecture

- Preserve boot flow during refactors.
- Keep `dashboard.py` as a compatibility shell until the new architecture is fully proven.
- Extract one layer at a time.
- Validate on Windows and Raspberry Pi.
- PiTFT verification is mandatory before tagging.

## Sprint 002 — Theme System

- Theme architecture should sit below widgets.
- Preserve exact operator appearance before adding visual variation.
- Runtime theme switching should be deferred until the base theme layer is stable.
- Small, focused sprints reduce risk.
## Sprint 018.1 — Stabilization

- Run a QA pass between sprints; it caught three defects the sprint checks missed.
- Keep one source of truth for the version (`VERSION`); never hardcode it in screens.
- An index is a cache, not the contract: Runtime must never hide a document that exists on disk.
- Mark sprint documents Complete in the same commit that finishes the sprint.

## Sprint 019 — Plugin Screens and Diagnostics

- Keep tests in the repository. Scratchpad QA scripts disappear; `tests/` is how the next contributor keeps main bootable.
- Test with real key presses. Setting `app.selected` directly hid that only 8 of 9 Home rows rendered and that search keys leaked into App bindings.
- In Textual, App bindings fire after `on_key`; a handler that consumes a key must call `event.prevent_default()` as well as `event.stop()`.
- Tests must never write operator data; redirect state paths in `conftest.py`.
- Guard plugin calls against `SystemExit`, not just `Exception`.
- YAML turns unquoted `off`, `on`, `yes`, `no` into booleans; quote such ids.

## Sprint 020 — Field Data Entry

- Prefer list rows (`+ New Entry`) over new hotkeys; it keeps the Navigation Standard intact.
- Every screen that shows operator-typed text must escape Rich markup.
- Edit plain files in place and keep everything you do not understand (notes, extra fields).

## Sprint 021 — Communications Capability

- Build capabilities as plugins on a shared kit; the dashboard stays the same size.
- Reference data people may act on in an emergency (frequencies, phone numbers) ships with license notes and is validated by tests.
- Give plugins a redirectable data root so tests never touch operator files.

## Sprint 022 — Navigation Capability

- Validate safety-relevant math against an independent library, then freeze reference values in tests.
- MGRS truncates; a parsed reference should be the centre of its square so it converts back to itself.
- Keep hardware optional: a capability should be fully useful without its sensor.

## Sprint 023 — Search Everywhere and Hardware

- Prefer stock Linux overlays (gpio-key) to custom drivers; zero code is the most reliable code.
- When hardware facts vary by board revision, document how to confirm rather than asserting one answer.
- A hang that does not reproduce still deserves a tripwire: faulthandler_timeout.

## Sprint 024 — Meshtastic Radio Plugin

- Wrap third-party hardware libraries in one small adapter; test everything else with a fake.
- Check library defaults that block (meshtastic waits 300 s); field equipment must stay responsive.
- Verify an unfamiliar API against the installed package, not memory.

## Sprint 025 — Community Edition

- Customization through plain YAML keeps communities in control and code untouched.
- Anything copied from removable media is untrusted: allow-list file types, refuse symlinks and unsafe ids, back up before replacing.
- Do the whole job or defer it: partial localization would be worse than none.

## Sprint 026 — Release Engineering

- Treat every archive from removable media as hostile: validate all members before writing anything.
- Git-ignored but tracked files cause pull conflicts on every unit; untrack them with a migration path.
- Generate per-install files from reference templates instead of editing the reference boot scripts.

## Sprint 027 — Net Tools

- Operator-typed targets go straight into command lines: validate them (no leading '-', no shell characters) and never use a shell.
- Slow work needs a background job, visible progress, and a real cancel that kills the process.
- Dual-use tools stay useful and trustworthy when scoped to assessment, gated by explicit authorization, and logged.
