# AEGIS OS
# Sprint 022
## Navigation Capability

Version: v0.22.0-alpha

Status: Complete

---

# Sprint Metadata

Sprint Type: Capability

Primary Components: AEGIS Runtime (geo service), Navigation plugin

Risk Level: Medium

Backward Compatibility: Required

Foundry Impact: None

Knowledge Pack Impact: None

---

# Sprint Goal

Replace the Navigation placeholder with offline navigation: coordinate
conversion, distance and bearing, waypoints, GPX files, and live GPS when a
receiver is attached. Combines roadmap v0.5 Navigation and the GPS plugin.

---

# Delivered

- `aegis/geo.py`: WGS84 coordinate service, pure Python, no new dependencies.
  - Parses decimal degrees, DMS, DDM (hemisphere letter before or after), UTM
    (`17R 358000 3092000`), and MGRS (`18SUJ2348606483`, spaces allowed).
  - Formats decimal, DMS, DDM, UTM, MGRS (with Norway/Svalbard zone
    exceptions).
  - Great-circle distance and initial bearing, 16-point compass.
  - Validated against pyproj and the `mgrs` library on 3,000 random points:
    UTM within 1 mm, MGRS strings identical (apart from zone zero-padding),
    MGRS round trip within 1 m.
- `plugins/navigation/` (`capability: navigation`):
  - Position (GPS): reads one report from `gpsd` on localhost; shows all
    formats, altitude, speed, heading, GPS time; Save as Waypoint. Without a
    receiver, a calm "No GPS" message.
  - Convert Coordinate: any format in, all formats out.
  - Distance & Bearing: between coordinates, waypoint names, or `here`.
    Bearings are true north, with a declination reminder.
  - Waypoints: `nav/waypoints.yaml`; `+ New Waypoint`; each shows all formats
    and distance/bearing from the GPS position when available.
  - GPX Files: `nav/gpx/*.gpx`; track and route lengths; import waypoints.
- Plugin kit: a form's submit handler may return a result page.

---

# GPS Setup (Raspberry Pi)

Wire a UART GPS (for example u-blox M8/M10) to GPIO 14/15, or use a USB
receiver, then:

```text
sudo apt install gpsd gpsd-clients
# /etc/default/gpsd: DEVICES="/dev/serial0" (UART) or "/dev/ttyACM0" (USB)
sudo systemctl enable --now gpsd
cgps -s   # confirm a fix
```

AEGIS only reads from gpsd; it changes no system configuration.

---

# Non Goals

- Offline map tiles (large; candidate for a future pack format).
- Magnetic declination model (bearings are true north).
- Setting the system clock from GPS (needs root; documented for a later
  hardware sprint).

---

# Verification

- `pytest`: 75 tests, including reference coordinates, every input format,
  a global MGRS round-trip grid, bad input, GPX parsing, a fake gpsd server,
  and a headless Home > Navigation > Convert flow.
- Compile and Foundry validation pass.
- Pending: Raspberry Pi, PiTFT, and GPS hardware verification.

---

Prepared Together.
