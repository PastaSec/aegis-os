// AEGIS Wrist Terminal: parametric forearm enclosure
// Raspberry Pi 3 Model B + Adafruit 2.8" PiTFT, rotary knob, 4 buttons,
// RGB status light, battery cradle with leather straps.
//
// Original AEGIS design (retro field-equipment style). Not a replica of any
// game prop. License: GPL-3.0-or-later, same as AEGIS OS.
//
// Usage (OpenSCAD 2021.01 or newer):
//   Open in OpenSCAD, pick `part` in the Customizer, F6, export STL. Or:
//   openscad -o shell.stl -D 'part="shell"' wrist_terminal.scad
//
// Coordinates: X runs along the forearm (+X toward the elbow, where the USB
// ports are), Y across the arm, Z up. The origin is the Raspberry Pi board's
// SD-card corner. Values marked MEASURE are best guesses: check them against
// your boards with calipers and print `fit_test` first.

/* [Part] */
part = "assembly"; // [assembly, shell, lid, cradle, knob, button_cap, button_plate, led_lens, fit_test]

/* [Wearer] */
// Arm the unit is worn on. Puts the knob at the hand end and the buttons
// nearest your body.
wear_on = "left"; // [left, right]
// Forearm circumference where the unit sits (mm), about 5 cm below the wrist.
forearm_circumference = 240;
// Forearms are wider than deep; >1 flattens the cradle curve.
arm_flatten = 1.25;
// Allowance for foam or leather padding under the cradle (mm).
arm_padding = 3;
strap_width = 25;
strap_thickness = 3;

/* [Raspberry Pi 3 (official drawing)] */
pi_size = [85, 56];
pi_pcb = 1.4;
pi_holes = [[3.5, 3.5], [61.5, 3.5], [3.5, 52.5], [61.5, 52.5]];
// Space under the Pi for solder joints and the SD socket.
pi_under_clearance = 3.5;
// Height of the USB jacks above the Pi board.
usb_height = 16;

/* [PiTFT 2.8 inch: MEASURE] */
// Gap from the Pi board's top to the PiTFT board's underside. MEASURE.
tft_gap = 11;
tft_pcb = 1.6;
// From the PiTFT board's top to the top of the screen glass. MEASURE.
glass_height = 4;
// Visible (active) screen area, landscape.
screen_active = [57.6, 43.2];
// Centre of the active area in Pi board coordinates. MEASURE.
screen_center = [32.5, 30];

/* [Controls] */
// Rotary encoder (EC11 style): bushing hole and knob.
encoder_hole = 7.4;
knob_d = 21;
knob_h = 14;
// Shaft: 6 mm D-shaft, 4.5 mm across the flat.
shaft_d = 6.1;
shaft_flat = 4.6;
// Tactile buttons (6x6 mm typical). MEASURE yours.
tact_size = 6;
tact_h = 5;
button_cap_d = 7;
button_pitch = 16;
led_hole = 5.2;
label = "AEGIS";

/* [Battery cradle] */
// Pocket for batteries and charger/boost boards (length along arm, width).
pocket_x0 = -18;
pocket_y0 = -2;
pocket_size = [100, 55];
pocket_depth = 9;
// Divider between charger boards (low y) and batteries (high y).
divider_y = 17;
cradle_floor = 2;
charge_port_y = 6;
switch_y = 26;

/* [Construction] */
wall = 2.4;
floor_t = 2;
lid_t = 3;
clearance = 1;
knob_zone = 28;
button_strip = 14;
corner_r = 4;
lug_r = 5;
lug_offset = 1.8;
// M3 heat-set inserts.
insert_d = 4.2;
insert_depth = 6;
screw_clear = 3.4;
// Retro screen bezel.
bezel_rim_w = 4;
bezel_rim_h = 3.5;
bezel_chamfer = 2.5;
antenna_d = 10;
antenna_h = 18;
antenna_bore = 6.5;

$fn = 48;

// ------------------------------------------------------------ derived
inner_x0 = -clearance - knob_zone;
inner_x1 = pi_size[0] + clearance;
left = wear_on == "left";
// Left arm: button strip on the GPIO-header side. Right arm: power-jack side.
inner_y0 = left ? -clearance : -clearance - button_strip;
inner_y1 = left ? pi_size[1] + clearance + button_strip : pi_size[1] + clearance;
ox0 = inner_x0 - wall;
ox1 = inner_x1 + wall;
oy0 = inner_y0 - wall;
oy1 = inner_y1 + wall;
yc = (oy0 + oy1) / 2;

pi_z = floor_t + pi_under_clearance;
board_top = pi_z + pi_pcb;
tft_z = board_top + tft_gap;
screen_top = tft_z + tft_pcb + glass_height;
shell_h = max(screen_top, board_top + usb_height + 0.5);

window = [screen_active[0] + 2, screen_active[1] + 2];
rim_outer = [window[0] + 2 * (bezel_chamfer + bezel_rim_w),
             window[1] + 2 * (bezel_chamfer + bezel_rim_w)];

knob_pos = [inner_x0 + knob_zone / 2, 28];
button_y = left ? (pi_size[1] + clearance + inner_y1) / 2 : (inner_y0 - clearance) / 2;
led_pos = [knob_pos[0], button_y];
label_pos = [knob_pos[0], left ? 7 : 49];
button_xs = [for (i = [0:3]) 20 + i * button_pitch];
antenna_pos = [78, left ? 6 : 50];
cable_hole = [-10, 28];
cradle_screws = [[-24, 4], [-24, 50], [40, button_y], [75, button_y]];
lug_centers = [[ox0 - lug_offset, oy0 - lug_offset], [ox1 + lug_offset, oy0 - lug_offset],
               [ox0 - lug_offset, oy1 + lug_offset], [ox1 + lug_offset, oy1 + lug_offset]];

// Arm curve for the cradle.
arm_r = forearm_circumference / (2 * PI) * arm_flatten + arm_padding;
half_w = (oy1 - oy0) / 2;
sag = arm_r - sqrt(arm_r * arm_r - half_w * half_w);
cradle_center_t = pocket_depth + cradle_floor;
cradle_depth = cradle_center_t + sag;

// Tactile button stack under the lid (lid underside = 0).
cap_flange_t = 1.2;
cap_flange_d = button_cap_d + 3;
cap_proud = 2.5;
tact_seat = 2;
plate_t = 3.5;
plate_top = -(cap_flange_t + 0.3 + tact_h - tact_seat);

echo(str("AEGIS wrist terminal: outer ", ox1 - ox0, " x ", oy1 - oy0, " mm; shell ", shell_h,
         " mm; cradle ", cradle_depth, " mm deep; arm radius ", arm_r, " mm"));
echo(str("Knob to bezel gap: ", (screen_center[0] - rim_outer[0] / 2) - (knob_pos[0] + knob_d / 2), " mm"));
assert(arm_r > half_w, "Cradle is wider than the arm curve: increase forearm_circumference or arm_flatten");

// ------------------------------------------------------------ helpers
module rounded_rect(size, r, center = false) {
    translate(center ? [-size[0] / 2, -size[1] / 2] : [0, 0])
        offset(r) offset(-r) square(size);
}

module outline2d() {
    union() {
        translate([ox0, oy0]) rounded_rect([ox1 - ox0, oy1 - oy0], corner_r);
        // Screw lugs, blended into the rounded corners.
        for (i = [0:3]) hull() {
            translate(lug_centers[i]) circle(r = lug_r);
            translate([i % 2 == 0 ? ox0 + corner_r : ox1 - corner_r,
                       i < 2 ? oy0 + corner_r : oy1 - corner_r]) circle(r = corner_r);
        }
    }
}

module box(x0, y0, z0, x1, y1, z1) {
    translate([x0, y0, z0]) cube([x1 - x0, y1 - y0, z1 - z0]);
}

// ------------------------------------------------------------ shell
module shell() {
    difference() {
        union() {
            linear_extrude(shell_h) outline2d();
        }
        box(inner_x0, inner_y0, floor_t, inner_x1, inner_y1, shell_h + 1);
        // Lid screws (heat-set inserts in the corner lugs).
        for (p = lug_centers) translate([p[0], p[1], shell_h - insert_depth]) cylinder(d = insert_d, h = insert_depth + 1);
        // Ethernet and USB jacks through the elbow-end wall.
        for (y = [[1.5, 19], [20.75, 37.25], [38.75, 55.25]])
            box(inner_x1 - 1, y[0], board_top - 0.5, ox1 + 1, y[1], board_top + (y[0] < 2 ? 14.5 : usb_height + 0.5));
        // Side vents.
        for (x = [6:6:78])
            if (left) box(x, oy0 - 1, board_top + 3, x + 2.4, inner_y0 + 1, shell_h - 4);
            else box(x, inner_y1 - 1, board_top + 3, x + 2.4, oy1 + 1, shell_h - 4);
        for (y = [4:6:50]) box(ox0 - 1, y, floor_t + 4, inner_x0 + 1, y + 2.4, shell_h - 4);
        // Cable to the battery cradle, and screws into the cradle.
        translate([cable_hole[0], cable_hole[1], -1]) cylinder(d = 10, h = floor_t + 2);
        for (p = cradle_screws) translate([p[0], p[1], -1]) cylinder(d = screw_clear, h = floor_t + 2);
    }
    // Pi standoffs with M2.5 pilot holes.
    for (h = pi_holes) translate([h[0], h[1], floor_t - 0.01]) difference() {
        cylinder(d = 6, h = pi_under_clearance + 0.01);
        cylinder(d = 2.2, h = pi_under_clearance + 1);
    }
}

// ------------------------------------------------------------ lid
module lid() {
    difference() {
        union() {
            linear_extrude(lid_t) outline2d();
            translate([screen_center[0], screen_center[1], lid_t - 0.01])
                linear_extrude(bezel_rim_h) rounded_rect(rim_outer, 3, center = true);
            translate([antenna_pos[0], antenna_pos[1], lid_t - 0.01]) {
                cylinder(d = antenna_d + 4, h = 2);
                cylinder(d = antenna_d, h = antenna_h);
            }
        }
        // Screen window with a deep chamfered bezel.
        translate([screen_center[0], screen_center[1], 0]) hull() {
            translate([-window[0] / 2, -window[1] / 2, -1]) cube([window[0], window[1], lid_t + 1]);
            translate([-window[0] / 2 - bezel_chamfer, -window[1] / 2 - bezel_chamfer, lid_t + bezel_rim_h])
                cube([window[0] + 2 * bezel_chamfer, window[1] + 2 * bezel_chamfer, 0.01]);
        }
        translate([knob_pos[0], knob_pos[1], -1]) cylinder(d = encoder_hole, h = lid_t + 2);
        translate([led_pos[0], led_pos[1], -1]) cylinder(d = led_hole, h = lid_t + 2);
        for (x = button_xs) translate([x, button_y, -1]) cylinder(d = button_cap_d + 0.6, h = lid_t + 2);
        for (p = lug_centers) translate([p[0], p[1], -1]) cylinder(d = screw_clear, h = lid_t + 2);
        translate([antenna_pos[0], antenna_pos[1], lid_t + 1]) cylinder(d = antenna_bore, h = antenna_h);
        translate([label_pos[0], label_pos[1], lid_t - 0.6])
            rotate(left ? 180 : 0) linear_extrude(1) text(label, size = 4, halign = "center", valign = "center",
                                   font = "Liberation Sans:style=Bold");
        // Tick marks around the knob.
        for (a = [-135:45:135]) translate([knob_pos[0], knob_pos[1], lid_t - 0.6])
            rotate(a + 90) translate([knob_d / 2 + 1, -0.4, 0]) cube([2.5, 0.8, 1]);
    }
}

// ------------------------------------------------------------ cradle
module cradle() {
    difference() {
        translate([0, 0, -cradle_depth]) linear_extrude(cradle_depth) outline2d();
        // Forearm.
        translate([ox0 - 20, yc, -cradle_center_t - arm_r]) rotate([0, 90, 0])
            cylinder(r = arm_r, h = ox1 - ox0 + 40, $fn = 180);
        // Battery and electronics pocket (closed by the shell floor).
        box(pocket_x0, pocket_y0, -pocket_depth, pocket_x0 + pocket_size[0], pocket_y0 + pocket_size[1], 1);
        for (p = cradle_screws) translate([p[0], p[1], -insert_depth]) cylinder(d = insert_d, h = insert_depth + 1);
        // USB-C charging port and power switch through the elbow-end wall.
        end = pocket_x0 + pocket_size[0];
        translate([end - 1, charge_port_y, -pocket_depth + 3.2]) rotate([0, 90, 0])
            hull() for (s = [-1, 1]) translate([0, s * 2.9, 0]) cylinder(d = 3.8, h = ox1 - end + 2);
        box(ox1 - 3.5, charge_port_y - 6.5, -pocket_depth - 0.3, ox1 + 1, charge_port_y + 6.5, -pocket_depth + 6.7);
        box(end - 1, switch_y - 2.75, -pocket_depth + 0.5, ox1 + 1, switch_y + 2.75, -pocket_depth + 3.1);
        box(ox1 - 3.5, switch_y - 6, -pocket_depth - 0.3, ox1 + 1, switch_y + 6, -pocket_depth + 5);
        // Strap loops: tunnels through each wing, leaving a bar for the strap.
        for (x = [ox0 + (ox1 - ox0) * 0.25, ox0 + (ox1 - ox0) * 0.75], s = [-1, 1])
            translate([x - (strap_width + 1) / 2, s > 0 ? oy1 - 16 : oy0 - 1, -cradle_depth + 4.5])
                cube([strap_width + 1, 17, strap_thickness + 1.5]);
    }
    // Low divider: charger boards on one side, batteries on the other.
    box(pocket_x0, divider_y - 0.8, -pocket_depth, pocket_x0 + pocket_size[0], divider_y + 0.8, -2);
}

// ------------------------------------------------------------ small parts
module knob() {
    difference() {
        union() {
            cylinder(d = knob_d + 3, h = 3);
            cylinder(d = knob_d, h = knob_h);
        }
        for (a = [0:15:359]) rotate(a) translate([knob_d / 2 + 0.3, 0, 4]) cylinder(d = 2, h = knob_h);
        translate([-0.6, knob_d / 2 - 6, knob_h - 1]) cube([1.2, 5, 2]);
        translate([0, 0, -1]) intersection() {
            cylinder(d = shaft_d, h = knob_h - 1);
            translate([-shaft_d / 2, -shaft_d / 2, 0]) cube([shaft_d, shaft_flat, knob_h]);
        }
    }
}

module button_cap() {
    cylinder(d = cap_flange_d, h = cap_flange_t);
    cylinder(d = button_cap_d, h = cap_flange_t + lid_t + cap_proud - 0.6);
    translate([0, 0, cap_flange_t + lid_t + cap_proud - 0.6])
        cylinder(d1 = button_cap_d, d2 = button_cap_d - 1.2, h = 0.6);
}

// Holds four tactile switches under the button holes; glue its posts to the lid.
module button_plate() {
    x0 = button_xs[0] - 12;
    x1 = button_xs[3] + 12;
    difference() {
        union() {
            box(x0, button_y - 6, plate_top - plate_t, x1, button_y + 6, plate_top);
            for (x = [x0 + 4, x1 - 4]) translate([x, button_y, plate_top - 0.01]) cylinder(d = 5, h = -plate_top);
        }
        for (x = button_xs) {
            translate([x - (tact_size + 0.3) / 2, button_y - (tact_size + 0.3) / 2, plate_top - tact_seat])
                cube([tact_size + 0.3, tact_size + 0.3, tact_seat + 1]);
            for (dx = [-3.25, 3.25], dy = [-2.25, 2.25])
                translate([x + dx, button_y + dy, plate_top - plate_t - 1]) cylinder(d = 1.4, h = plate_t + 2);
        }
    }
}

module led_lens() {
    intersection() {
        translate([0, 0, 0]) sphere(d = 10);
        translate([-6, -6, 0]) cube([12, 12, 6]);
    }
    translate([0, 0, -(lid_t - 0.4)]) difference() {
        cylinder(d = led_hole - 0.3, h = lid_t - 0.4 + 0.01);
        translate([0, 0, -1]) cylinder(d = 3, h = lid_t);
    }
}

// Sits on the screen glass with pins in the PiTFT's mounting holes, to check
// screen position and glass height before printing the full lid.
module fit_test() {
    difference() {
        translate([-2, -2, 0]) cube([pi_size[0] - 18, pi_size[1] + 4, 1.2]);
        translate([screen_center[0] - window[0] / 2, screen_center[1] - window[1] / 2, -1])
            cube([window[0], window[1], 3]);
    }
    for (h = pi_holes) translate([h[0], h[1], 1.19]) cylinder(d = 2.3, h = glass_height + 1.5);
}

// ------------------------------------------------------------ assembly view
module ghost_boards() {
    color([0.1, 0.5, 0.2, 0.8]) translate([0, 0, pi_z]) cube([pi_size[0], pi_size[1], pi_pcb]);
    color([0.7, 0.7, 0.7, 0.8]) translate([pi_size[0] - 21, 2, board_top]) cube([22, 52, usb_height]);
    color([0.1, 0.2, 0.6, 0.8]) translate([0, 0, tft_z]) cube([65, pi_size[1], tft_pcb]);
    color([0.05, 0.05, 0.05, 0.9])
        translate([screen_center[0] - 34.6, screen_center[1] - 25, tft_z + tft_pcb]) cube([69.2, 50, glass_height]);
}

module assembly() {
    color("DarkOliveGreen") cradle();
    color("OliveDrab") shell();
    ghost_boards();
    color("DarkKhaki") translate([0, 0, shell_h]) lid();
    color("Goldenrod") translate([knob_pos[0], knob_pos[1], shell_h + lid_t + 1]) knob();
    for (x = button_xs) color("Goldenrod") translate([x, button_y, shell_h - cap_flange_t]) button_cap();
    color([1, 0.3, 0.2, 0.7]) translate([led_pos[0], led_pos[1], shell_h + lid_t]) led_lens();
}

// ------------------------------------------------------------ parts, print orientation
if (part == "assembly") assembly();
else if (part == "shell") shell();
else if (part == "lid") lid();
else if (part == "cradle") rotate([180, 0, 0]) cradle();
else if (part == "knob") translate([0, 0, knob_h]) rotate([180, 0, 0]) knob();
else if (part == "button_cap") button_cap();
else if (part == "button_plate") translate([0, 0, -(plate_top - plate_t)]) button_plate();
else if (part == "led_lens") led_lens();
else if (part == "fit_test") fit_test();
