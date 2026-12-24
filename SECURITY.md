# Security Policy

## Model

AEGIS runs offline on a device the operator controls. It has no network
services, accounts, or telemetry. The main risks are what goes onto the unit:

- **Plugins are code.** A plugin runs inside AEGIS with the operator's
  permissions. Install plugins only from sources you trust, and read them
  first. AEGIS contains plugin crashes but does not sandbox plugin code.
- **Knowledge Packs from USB** are copied as content only: Markdown, text,
  YAML, JSON, and images. Scripts and symlinks are skipped, pack ids are
  validated, and a replaced pack is kept in `state/pack-backups/`.
- **Backups** are validated before restore: only known data folders, no
  absolute paths, `..`, links, or devices. A safety backup is written first.
- **Net Tools** (`install.sh --nettools`) gives `nmap` and `tcpdump` raw
  network capabilities so AEGIS can run them without root. On a shared
  machine, any local user could then scan or capture traffic; remove with
  `sudo setcap -r $(command -v nmap)` (and the same for tcpdump). Assessment
  tools require the operator to confirm authorization per target; each
  confirmation is logged in `logs/aegis.log`. They identify and check only:
  no exploitation, password guessing, or traffic interference.
- **SSH** is the maintenance path. Use key authentication and keep the OS
  updated when the unit is online.

## Reporting a vulnerability

Please report security issues privately through GitHub's
"Report a vulnerability" (Security tab) on the repository rather than in a
public issue. Include steps to reproduce and the AEGIS version (`VERSION`).
