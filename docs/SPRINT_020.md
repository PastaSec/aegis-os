# AEGIS OS
# Sprint 020
## Field Data Entry

Version: v0.20.0-alpha

Status: Complete

---

# Sprint Metadata

Sprint Type: Capability Enhancement

Primary Components: AEGIS Runtime (Journal, Inventory, Widgets)

Risk Level: Medium

Backward Compatibility: Required (existing files read unchanged)

Foundry Impact: None

Knowledge Pack Impact: None

---

# Sprint Goal

Let the operator write Field Journal entries and maintain Inventory from the
keyboard, in plain Markdown files, without leaving AEGIS.

---

# Background

Journal and Inventory were read-only: entries had to be written over SSH. A
field notebook that cannot take notes in the field does not meet the
Journal principle ("Fast. Simple. Timestamped. Searchable.") or the Inventory
questions ("What? Where? How many? When does it expire?").

---

# Delivered

- `aegis/models/text_input.py`: simple text entry. Typing appends, Backspace
  deletes, Ctrl+U clears. Single-line fields: Enter saves, Esc cancels.
  Multi-line notes: Enter adds a line, Esc saves.
- Field Journal: `+ New Entry` is the first row of the Journal list (files go to
  `journal/daily/`) and of each category. Entries are saved as
  `journal/<category>/YYYY-MM-DD-HHMMSS.md` with the first line as the title
  and a `Time:` line. Titles shown from each entry's first heading.
- Inventory: items show `Quantity`, `Location`, `Status`, and `Expires` as
  selectable rows; Enter edits a field in place, preserving notes. `+ New Item`
  creates an item from a template. Expired items show `[EXPIRED]`; items
  expiring within 30 days show `[expires soon]`.
- New entries and items are immediately searchable (Universal Search already
  covers Journal and Inventory).
- No new navigation keys: new entries are list rows, and text screens show
  their own key hints.

---

# Defects Fixed

- Typing `[` in Search could raise a Rich markup error; user text is now
  escaped in the search box, editors, and titles.

---

# Non Goals

- No cursor movement or rich editing.
- No deletion of entries or items from the Runtime (files can be removed over
  SSH; deliberate to avoid accidental loss in the field).
- No boot, Foundry, or Knowledge Pack changes.

---

# Verification

- `pytest`: 46 tests, including headless flows that type a journal entry
  containing `q` and `r`, and edit an inventory quantity. Tests run against
  temporary copies of `journal/` and `inventory/`.
- Compile and Foundry validation pass.
- Pending: Raspberry Pi and PiTFT verification by the operator.

---

Prepared Together.
