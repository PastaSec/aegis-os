# AEGIS OS
# Hardware Guide

Version: v0.23.0-alpha
Status: Living Document

---

# Purpose

How to build and extend an AEGIS field terminal. AEGIS runs with nothing but a
Raspberry Pi and a screen; every add-on below is optional, and each AEGIS
capability works without its hardware.

Changes to `/boot/firmware/config.txt` and system services are made by the
operator, never automatically by AEGIS. Back up `config.txt` before editing.

---

# Reference Build

| Part | Notes |
|---|---|
| Raspberry Pi Zero 2 W, 3, 4, or 5 | Pi Zero 2 W is the most portable; Pi 4/5 are fastest. |
| Adafruit PiTFT 2.8" (320x240) | `dtoverlay=pitft28-resistive,rotate=90,speed=32000000,fps=20` |
| microSD card, 16 GB+ | Raspberry Pi OS **Lite** recommended (boots faster, no desktop competing for the console). |
| USB or Bluetooth keyboard | Any keyboard works; see PiTFT buttons below for keyboard-free use. |

Pins used by the PiTFT: SPI0 (GPIO 7-11) plus its control pins (GPIO 24/25 on
most revisions). Keep add-ons off those pins.

---

# Keyboard-Free Navigation: PiTFT Buttons

Some PiTFT boards have tactile buttons. Linux can turn them into arrow keys
with the stock `gpio-key` overlay, so AEGIS needs no code. Adafruit documents
the 2.8" PiTFT buttons on GPIO 23, 22, 27, and 18; confirm the pins for your
board revision before wiring the overlay.

Add to `/boot/firmware/config.txt` (one line per button):

```text
dtoverlay=gpio-key,gpio=23,active_low=1,gpio_pull=up,keycode=103,label="UP"
dtoverlay=gpio-key,gpio=22,active_low=1,gpio_pull=up,keycode=108,label="DOWN"
dtoverlay=gpio-key,gpio=27,active_low=1,gpio_pull=up,keycode=28,label="ENTER"
dtoverlay=gpio-key,gpio=18,active_low=1,gpio_pull=up,keycode=1,label="ESC"
```

Keycodes: 103 Up, 108 Down, 28 Enter, 1 Esc. Reboot. Up/Down/Enter/Esc then
drive every AEGIS screen (Navigation Standard). If GPIO 18 drives your
backlight, pick another free pin for Esc.

---

# Clock: DS3231 Real-Time Clock (recommended)

A Raspberry Pi has no clock battery. Offline, it boots with the wrong time and
journal timestamps are wrong. Diagnostics warns about this.

A DS3231 module (about $5) on I2C (GPIO 2/3, free with the PiTFT):

```text
# /boot/firmware/config.txt
dtparam=i2c_arm=on
dtoverlay=i2c-rtc,ds3231
```

Set the time once while online (`sudo hwclock -w`); the Pi keeps it afterwards.
A GPS receiver also provides time (see below).

---

# GPS (Navigation)

Any receiver that `gpsd` supports. Recommended: a u-blox M8 or M10 UART module
(for example Beitian BN-180 or BN-220, about $12-20) or any USB GPS.

UART wiring: GPS TX → Pi GPIO 15 (RXD), GPS RX → GPIO 14 (TXD), 3.3 V, GND.

1. `sudo raspi-config` → Interface Options → Serial Port: login shell **No**,
   serial hardware **Yes** (this removes `console=serial0` from `cmdline.txt`).
2. Install and point gpsd at the device:

   ```text
   sudo apt install gpsd gpsd-clients
   # /etc/default/gpsd: DEVICES="/dev/serial0" (UART) or "/dev/ttyACM0" (USB)
   sudo systemctl enable --now gpsd
   cgps -s
   ```

3. AEGIS Navigation > Position shows the fix. Waypoints show distance and
   bearing from your position.

---

# Mesh Radio: Meshtastic (Communications)

Meshtastic gives off-grid text messaging over LoRa with no license. AEGIS's
Communications message board already queues outgoing messages for a radio.

Options (US 915 MHz versions):

- **Seeed XIAO ESP32-S3 + Wio-SX1262** (about $10 for the radio board if you
  own the XIAO). Official Meshtastic device. The Wio-SX1262 uses the same
  board-to-board connector as the XIAO Sense camera, so remove the camera.
- **LilyGO T-Beam** (about $40-50): LoRa radio and GPS on one board.
- **Heltec V3** (about $20): small board with screen.

Flash with the Meshtastic Web Flasher, connect to the Pi by USB (appears as
`/dev/ttyACM0` or `/dev/ttyUSB0`), and set the region once:

```text
pip install meshtastic
meshtastic --set lora.region US
```

Note: a Flipper Zero's sub-GHz radio is not LoRa and cannot join a Meshtastic
mesh.

---

# Power

- **Pi Zero 2 W**: PiSugar 3 battery board, or any 5 V USB power bank.
- **Pi 4/5**: a UPS HAT or a 5 V 3 A power bank.
- A bare 3.7 V LiPo cannot power a Pi directly; it needs a 5 V boost
  converter, and a TP4056 charger alone does not provide pass-through power.
- Hardware and Diagnostics show battery level when the battery board reports
  through Linux `power_supply` (many UPS HATs do).

Diagnostics reports under-voltage and throttling: if Power shows a warning,
use a stronger supply or shorter cable.

---

# Optional Add-Ons From Common Parts

- Status LED or buzzer on a free GPIO through a transistor (for example
  PN2222 with a base resistor) for alerts.
- Reed switch on a free GPIO as a lid sensor.
- 3D-printed or laser-cut enclosure; leave airflow for the CPU.

---

# Enclosures

`hardware/wrist-terminal/` is a parametric, 3D-printable forearm enclosure
for the Raspberry Pi 3 and 2.8" PiTFT, with a rotary knob, four buttons, a
status light, and a battery cradle (OpenSCAD). It is a first draft: measure
your boards and print its fit test first. See its README.

# Verifying a Build

Open Plugins > Diagnostics. Expect OK or SKIP for Display, Power, Temp, Clock,
Battery, and Storage. Every WARN or FAIL explains what to do in plain language.

Prepared Together.
