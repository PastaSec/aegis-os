# AEGIS OS

**Autonomous Emergency & General Information System**

An offline-first field terminal for knowledge, communications, and community
resilience. It runs on a Raspberry Pi with a small 320x240 screen and a
keyboard. It needs no Internet, no cloud services, and no accounts.

> Knowledge. Communication. Resilience.

When normal infrastructure becomes unreliable, AEGIS keeps the references,
contacts, plans, supplies list, and radio tools a household or response team
needs in one pocket-sized, keyboard-driven console.

**Status:** alpha (`VERSION`). Used on the reference build every day; expect
rough edges. Field reports are welcome.

## What it does today

| Capability | What you get |
|---|---|
| **Knowledge** | Offline Knowledge Packs (Medical, FEMA, Florida hurricane, Linux) with a scrollable reader, favorites, and recents. Install more from a USB drive. |
| **Search** | One search across documents, journal, inventory, contacts, frequencies, and waypoints. Filters such as `journal:` and `inventory:`. |
| **Field Journal** | Write timestamped Markdown entries on the device, by category. |
| **Inventory** | Supplies with quantity, location, and expiry dates. Expired and soon-to-expire items are flagged. |
| **Communications** | Emergency contacts, a frequency reference (NOAA weather, FRS/GMRS, MURS, CB, marine, amateur, aviation) with license notes, and message drafts. |
| **Mesh radio** | Send and receive text over a Meshtastic LoRa radio on USB (optional). |
| **Navigation** | Convert coordinates between decimal, DMS, UTM, and MGRS. Distance and bearing to saved waypoints, GPX import, and live GPS through gpsd. |
| **Net Tools** | Network status, Wi-Fi and Bluetooth survey, ping, traceroute, DNS, port checks, subnet calculator. Authorized security assessment: host discovery, port and service scans, a plain-language security check, TLS and HTTP header checks, packet capture. Results save to the Journal. |
| **Diagnostics** | Self-test of storage, temperature, power and undervoltage, battery, display, clock, network, and plugins. |
| **Community setup** | Unit name and profiles (Family, CERT, ARES / Ham, SAR, Vehicle) that reorder Home and create starter categories. |
| **Backup** | Back up and restore all operator data to a USB drive. Restore is validated and never deletes files. |
| **Plugins** | New capabilities ship as plugins. A plugin that crashes shows a friendly message and AEGIS keeps running. |

Everything an operator writes is plain Markdown or YAML in ordinary folders
(`journal/`, `inventory/`, `comms/`, `nav/`), readable without AEGIS.

## Hardware

Reference build: Raspberry Pi 3 Model B, Adafruit 2.8" PiTFT (resistive), and
a USB keyboard. It also runs over HDMI, over SSH, or on a desktop for
development. Optional extras are a GPS receiver (gpsd), a Meshtastic LoRa
radio, an RTC module, and a UPS or battery HAT. See
[docs/HARDWARE_GUIDE.md](docs/HARDWARE_GUIDE.md).

## Install on a Raspberry Pi

```text
sudo apt install -y git
git clone https://github.com/PastaSec/aegis-os.git ~/aegis-os
cd ~/aegis-os
./scripts/install.sh              # install and run with: .venv/bin/aegis
./scripts/install.sh --appliance  # also start AEGIS on the screen at boot
```

Update later with `./scripts/update.sh`. Operator data is kept.

## Keys

| Key | Action |
|---|---|
| Up / Down | Move |
| Enter | Open / select |
| Esc | Back |
| `/` | Search everywhere |
| R | Refresh |
| Q | Quit |

## Develop

```text
python -m venv .venv
.venv/bin/pip install -e ".[dev,foundry-pdf]"
.venv/bin/aegis
python -m pytest
```

Start with [CONTRIBUTING.md](CONTRIBUTING.md). Specifications:
[Plugins](docs/PLUGIN_SPEC.md), [Knowledge Packs](docs/PACK_SPEC.md),
[Foundry](docs/FOUNDRY_SPEC.md), [Runtime](docs/RUNTIME_SPEC.md),
[Architecture](docs/ARCHITECTURE.md). Project state and history:
[docs/STATE_OF_PROJECT.md](docs/STATE_OF_PROJECT.md),
[CHANGELOG.md](CHANGELOG.md), [ROADMAP.md](ROADMAP.md).

The repository has two systems:

- **Runtime** (`aegis/`, `plugins/`): the lightweight field terminal on the Pi.
- **Foundry** (`tools/aegis_foundry/`): desktop tooling that turns source
  documents into validated Knowledge Packs. Heavy processing stays here.

## Safety and responsibility

- Medical content is a memory aid for trained people, **not medical advice**.
  Call emergency services when you can.
- Radio transmission rules depend on your license and country. The frequency
  reference notes license requirements; follow them.
- Net Tools assessment features are for networks you own or are authorized
  to test; AEGIS asks you to confirm and logs it. They do not exploit
  anything.
- Plugins are code. Install only plugins you trust. See [SECURITY.md](SECURITY.md).

## License

AEGIS OS is free software under the
[GNU General Public License v3.0 or later](LICENSE). You may use, study,
share, and modify it. If you distribute a modified version, you must share its
source under the same license.

Knowledge Pack content is covered by the same license unless a pack states
otherwise. Third-party material inside a pack keeps its original terms (for
example, FEMA publications are US government works).

## Not goals

AEGIS is not a desktop replacement, a media center, a cloud application, or
a toolkit for unauthorized activity.

## Guiding question

> Does this improve knowledge, communication, coordination, or operational
> awareness for the people relying on it?

The deck is the interface. The library is the memory. The community is the
mission.
