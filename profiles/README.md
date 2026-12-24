# AEGIS Profiles

A profile tailors AEGIS to a role without changing code. Choose one in
Plugins > Setup > Profile. Applying a profile:

- reorders the Home menu (`home_order`); items not listed keep their default
  place after the listed ones, so no capability is ever removed;
- creates starter Field Journal and Inventory categories (never deletes).

To make your own, copy any `.yaml` file here, change it, and share it.
Fields: `name`, `description`, `home_order`, `journal_categories`,
`inventory_categories`, `featured_packs` (pack ids to look at first).
