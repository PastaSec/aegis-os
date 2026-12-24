# AEGIS OS
# Sprint 027
## Net Tools: Network, Diagnostics, and Authorized Assessment

Version: v0.27.0-alpha

Status: Complete

---

# Sprint Goal

Give operators a field network toolkit: find out what works, what is on the
network, and what is exposed, on networks they own or are authorized to test.

# Delivered

- `aegis/jobs.py`: background `Job` (thread, elapsed time, cancel kills the
  running command, errors logged and shown in plain language).
- `plugin_kit.JobPage` and `PageStack.is_live()`; the Runtime redraws a live
  plugin page every 2 seconds. Reusable by any plugin.
- `aegis/nettools.py` (service, no rendering):
  - Network status (interfaces, gateway, DNS, local network, Internet
    reachability), Wi-Fi survey with 2.4 GHz channel advice (nmcli),
    Bluetooth scan (bluetoothctl), USB devices with known IDs (Flipper,
    Meshtastic radios, GPS, RTL-SDR).
  - Ping, traceroute (traceroute / tracepath / tracert), DNS and reverse
    lookup, TCP port check, subnet calculator.
  - Assessment: host discovery (nmap ping sweep; ARP-table fallback), port
    scan, service scan, security check (nmap "default and safe" scripts plus
    plain-language findings with severity and fix advice), TLS certificate
    check, HTTP security-header check, packet capture to `logs/captures/`.
  - `validate_target` refuses option-like input (`-oX`), whitespace, shell
    characters, and ranges over /22. Commands run without a shell, with
    timeouts.
- `plugins/nettools/`: Network, Net Tools, Security Assessment, Rules of Use,
  Setup Help. Assessment tools require typing YES once per target per session
  (an authorized network covers its hosts); confirmations go to
  `logs/aegis.log`. S saves any result to the Journal (`journal/net-tools/`).
- `scripts/install.sh --nettools`: installs nmap, tcpdump, traceroute, bluez
  and grants raw-network capabilities to nmap and tcpdump only (AEGIS never
  runs as root). Documented in SECURITY.md.

# Non Goals (deliberate)

- Exploitation, password guessing or cracking, deauthentication, jamming, or
  any traffic interference. AEGIS is a community tool; these belong on a
  separate, purpose-built system (for example a Kali Linux card) used under
  an engagement agreement.
- Interactive serial terminal (planned with the Flipper plugin).

# Verification

- `pytest`: 140 tests, including target validation against injection, nmap
  XML parsing and audit findings, nmcli/ping/bluetoothctl parsing, job
  cancel killing a real process, contained job errors, port check and HTTP
  header check against local servers, the authorization flow (refusal, YES,
  logging), saving to the Journal, and Esc cancelling a running job.
- Smoke test on the development PC against the home LAN: discovery found all
  six hosts; the router service scan and security check reported correctly.

---

Prepared Together.
