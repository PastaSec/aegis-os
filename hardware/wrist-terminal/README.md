# AEGIS Wrist Terminal

A forearm-mounted AEGIS console: Raspberry Pi 3 Model B, Adafruit 2.8" PiTFT,
a rotary knob, four buttons, an RGB status light, and a battery cradle with
leather straps. Original AEGIS design in a retro field-equipment style.

![Wearer's view](images/wearer-view.png)
![Elbow end: USB ports, charge port, power switch](images/elbow-end.png)

**Status: first draft, not yet printed.** Board positions marked MEASURE in
`wrist_terminal.scad` are best guesses. Measure your boards and print the fit
test before the full parts.

About 120 x 77 mm on the arm, 23.5 mm shell plus lid and bezel, and a cradle
about 28 mm deep at the edges (24 cm forearm).

## Files

- `wrist_terminal.scad`: the parametric model (OpenSCAD 2021.01+). All sizes
  are settings at the top, also shown in OpenSCAD's Customizer.
- `images/`: renders.
- STL files are not committed until the design has been test-printed;
  generate them as shown below.

## 1. Measure (10 minutes, calipers)

With the PiTFT plugged onto the Pi 3:

| Setting | How to measure |
|---|---|
| `tft_gap` | Top of the Pi board to the underside of the PiTFT board. |
| `glass_height` | Top of the PiTFT board to the top of the screen glass. |
| `screen_center` | Centre of the lit screen area, measured from the Pi's SD-card end (x) and from its power-jack edge (y). |
| `tact_size`, `tact_h` | Your small buttons: body width and total height. |
| Batteries | Each LiPo's length, width, thickness (pocket is 100 x 55 x 9 mm). |
| `forearm_circumference` | Tape measure around your forearm where the unit sits, about 5 cm below the wrist. |
| `wear_on` | `left` or `right` arm. Puts the knob at your hand end and the buttons nearest your body. |

## 2. Make the STLs

```text
openscad -o fit_test.stl -D 'part="fit_test"' wrist_terminal.scad
```

Parts: `fit_test`, `shell`, `lid`, `cradle`, `knob`, `button_cap` (print 4),
`button_plate`, `led_lens`. Add `-D 'wear_on="right"'` or other settings as
needed. Each part comes out in its print orientation.

## 3. Print

PETG recommended (heat from the Pi, sweat, sun). 0.2 mm layers, 4 walls,
25% gyroid infill.

1. **`fit_test` first** (about 30 minutes). Turn it over and set it on the
   screen glass with its pins in the PiTFT's mounting holes. The window should
   frame the lit area and the plate should sit flat on the glass. Adjust
   `screen_center` and `glass_height` until it does.
2. `shell`: open side up, no supports.
3. `lid`: flat side down. The bezel and antenna stub face up.
4. `cradle`: already flipped for printing (top face on the bed).
5. `knob` (upside down, as exported), `button_cap` x4, `button_plate`.
6. `led_lens`: translucent or clear filament. Print stem-up with supports, or
   skip it and use a diffused LED.

The multicolor unit can do the knob and caps in an accent color. The laser
can engrave a front plate or the leather straps.

## 4. Parts

On hand (see the inventory): Raspberry Pi 3, PiTFT 2.8", 4 small buttons,
RGB LED, resistors, active buzzer, PN2222, 1N4007, 2x EEMB 820 mAh LiPo,
TP4056 USB-C charger, jumper wire, leather.

To buy:

| Part | Note | Approx. |
|---|---|---|
| EC11 rotary encoder, 6 mm D-shaft, with push switch | the knob | $2 |
| 5 V boost converter, 2.5 A or more | a Pi 3 can draw over 1 A at peaks | $5 |
| M3 heat-set inserts (8) and M3 x 8 button-head screws (8) | lid and cradle | $10 kit |
| M2.5 x 6 screws (4) | Pi into standoffs | $3 |
| Mini slide switch (SS12D00 style) | battery on/off | $1 |
| Short right-angle micro-USB pigtail | boost to Pi | $4 |
| Foam padding, strap buckles or rivets | comfort and straps | |

## 5. Wiring plan

The PiTFT covers the GPIO header. Solder wires to the **underside** of the
Pi's header pins (the through-hole joints under the board) and route them
sideways. If they need more room, raise `pi_under_clearance`.

| Function | GPIO (BCM) | Note |
|---|---|---|
| Buttons 1-4 | 17, 22, 23, 27 | to GND when pressed; internal pull-ups |
| Knob A / B / push | 5, 6, 26 | EC11 common pin to GND |
| Status light R / G / B | 12, 16, 20 | 330 ohm resistor on each; common cathode to GND |
| Buzzer | 13 | through PN2222 with 1 kohm base resistor; 1N4007 across the buzzer |
| Reserved | 2, 3 | I2C for a future DS3231 clock |

These avoid the PiTFT's pins (SPI 7-11, GPIO 24 and 25). Never connect
5 V to a GPIO pin.

**Power:** LiPo cells in parallel → TP4056 (B+ / B-) → slide switch → boost
converter input. Boost 5 V output → micro-USB pigtail → Pi.

- Connect cells in parallel only when both are at the same voltage, and use
  cells with built-in protection.
- The TP4056 is not designed to charge while powering a load: switch the unit
  off to charge.
- Expect roughly 1.5-2 hours on two 820 mAh cells (estimate; a Pi 3 draws
  about 2-3 W with the screen). Measure it and record the result here.
- The Pi 3 runs warm in an enclosure. Watch the temperature in AEGIS
  Diagnostics on the first long run.

## 6. Assemble

1. Press the heat-set inserts into the shell's four corner lugs and the
   cradle's four top holes.
2. Put the batteries and boards in the cradle pocket (boards on the
   charge-port side of the divider). Fit the switch and the USB-C port in the
   end wall.
3. Screw the Pi into the shell standoffs; plug in the PiTFT.
4. Bring the power lead up through the hole in the shell floor. Screw the
   shell to the cradle from inside.
5. Mount the encoder and LED in the lid, drop the caps in, glue the button
   plate's posts to the lid underside with the switches in their pockets.
6. Wire per the plan, close the lid with four screws, fit the knob.
7. Thread leather straps through the cradle's strap loops; add foam.

If the picture is upside down for your arm, change `rotate=90` to `rotate=270`
on the PiTFT line in `/boot/firmware/config.txt`.

## AEGIS software support

The buttons, knob, status light, and buzzer need small additions to AEGIS and
two lines in the Pi's boot configuration; those are tracked as a separate
piece of work. Until then, a USB keyboard works as usual.

## License

GPL-3.0-or-later, like the rest of AEGIS OS.
