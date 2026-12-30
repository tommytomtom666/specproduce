# Linear axis from purchased parts

Generated automatically from version 1. Please make changes to the design, not in this file.

Move a carriage with a load of about 3 kg by motor, built around the uploaded purchased parts.

## Requirements

| No. | Requirement | Type | Level | Target | Actual | Result |
|---|---|---|---|---|---|---|
| A-01 | The uploaded purchased parts are installed and not rebuilt | F | System | – | – | check visually |
| A-02 | Every screw hole of the made parts meets the hole in the uploaded model | F | System | <= 0.05 | 0 | met |
| A-03 | Parts do not interfere | F | System | <= 1 | 0 | met |
| A-04 | Stroke at least 150 mm | F | System | >= 150 | 200 | met |
| A-05 | The carriage travels the full stroke without hitting anything | F | System | <= 1 | 0 | met |
| A-06 | Coupling bores match motor shaft and lead screw | F | Subassembly B2 | <= 0.05 | 0 | met |
| A-07 | Motor shaft and lead screw sit at least 8 mm deep in the coupling | M | Subassembly B2 | >= 8 | 11.75 | met |
| A-08 | The motor has reserve: usable torque at least 1.2 times the requirement | F | Subassembly B2 | >= 1.2 | 2.133 | met |
| A-09 | The lead screw stays below 80 % of its critical speed | M | Subassembly B2 | >= 1 | 10.37 | met |
| A-10 | Guide shafts bend at most 0.5 mm under load | M | Subassembly B3 | <= 0.5 | 0.3433 | met |
| A-11 | Linear bearings with a static safety of at least 3 | M | Part K12 | >= 3 | 21.32 | met |
| A-12 | Nut bracket with safety against yielding of at least 3 | M | Part K05 | >= 3 | 11.83 | met |
| A-13 | Nut bracket gives way by at most 0.1 mm under feed | W | Part K05 | <= 0.1 | 0.0188 | met |
| A-14 | Nut bracket can be bent | F | Part K05 | <= 0 | 0 | met |
| A-15 | Motor, bearings and nut stay at least 1 mm above the base plate | F | Subassembly B1 | >= 1 | 3 | met |
| A-16 | Total mass without load at most 5 kg | W | System | <= 5 | 3.489 | met |
| D-shaft_spacing | Centre to centre of the two guide shafts | F | Subassembly B1, B3, B4 | == 90 | 90 | met |
| D-bearing_plate_gap | Clear distance between the two bearing plates, 10 mm per shaft support and 5 mm of reserve on each side | F | Subassembly B1, B2, B3 | == 350 | 350 | met |
| D-travel_space | Clear distance between the shaft supports in which the carriage travels | F | Subassembly B1, B3, B4 | == 330 | 330 | met |
| D-plate_thickness | Thickness of motor plate and bearing plates that shaft, lead screw and screws pass through | F | Subassembly B1, B2, B3 | == 10 | 10 | met |
| D-screw_nut_offset | Distance of the nut axis from the lead screw axis, measured across the axis | F | Subassembly B2, B4 | == 0 | 0 | met |
| D-parts | Parts as specified (quantity, bounding dimensions) | W | System | – | – | met |

## Parameter

| Name | Meaning | Value | from | to | Unit |
|---|---|---|---|---|---|
| `stroke` | Stroke | 200 | 150 | 400 | mm |
| `carriage_l` | Length of the carriage | 120 | 100 | 200 | mm |
| `shaft_distance` | Distance of the guide shafts | 90 | 80 | 160 | mm |
| `plate_d` | Thickness of the plates | 10 | 8 | 10 | mm |
| `last_kg` | Load on the carriage | 3 | 0 | 6 | kg |
| `feed_force` | Feed force | 60 | 0 | 200 | N |
| `pose` | Position of the carriage | 30 | 0 | 100 | % |

## Main and interface dimensions

| Main dimension | Meaning | Value | Formula | Used by |
|---|---|---|---|---|
| `shaft_spacing` | Centre to centre of the two guide shafts | 90 mm | shaft_distance | B1, B3, B4 |
| `bearing_plate_gap` | Clear distance between the two bearing plates, 10 mm per shaft support and 5 mm of reserve on each side | 350 mm | stroke + carriage_l + 30 | B1, B2, B3 |
| `travel_space` | Clear distance between the shaft supports in which the carriage travels | 330 mm | bearing_plate_gap - 20 | B1, B3, B4 |
| `plate_thickness` | Thickness of motor plate and bearing plates that shaft, lead screw and screws pass through | 10 mm | plate_d | B1, B2, B3 |
| `screw_nut_offset` | Distance of the nut axis from the lead screw axis, measured across the axis | 0 mm | fixed | B2, B4 |

## Assumptions

- Claude chose the product and the purchased parts for this example, the only specification was that uploaded components are installed
- Axis lies horizontally, 3 kg load, 60 N feed, 50 mm/s, 1 m/s²
- At 50 mm/s half the holding torque is still usable, no torque curve was available
- Thread friction 0.2 (steel on brass, dry), rolling friction 0.01
- Nut bracket of S235JR with 235 MPa yield strength, in aluminium it would be below safety 3 at 150 N feed
- Bolt circle and flange of the nut, mounting dimensions of the NEMA 23 motor and outer dimensions of the 6.35 to 8 mm coupling are common dimensions without a data sheet
- Machine park contains sample values

## Notes

- The STEP models of the purchased parts are simplified and built from data sheet dimensions. Upload the manufacturer's files before production.
- Swapping to the NEMA 23 motor also needs the 6.35 to 8 mm coupling. Without it A-06 reports the error.
- The manufacturer gives no permissible torque for the coupling.
- No load ratings are available for the flange bearing, so the bearing force is not verified.
- Limit switches, cover of the lead screw and cable routing are missing. There is a crushing hazard between carriage and bearing plate.

## Made parts

The machine park still contains sample values. Workstations and times are therefore only an illustration.

### K01 Base plate

- Quantity: 1
- Material: EN AW-5754
- Dimensions: Bounding dimensions 420.2 × 126 × 10
- Mass per piece: 1.417 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Milling: 3-axis machining centre (BAZ-1)

### K02 Motor plate

- Quantity: 1
- Material: EN AW-5754
- Dimensions: Bounding dimensions 54.3 × 51.2 × 10
- Mass per piece: 0.0627 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Drilling: 3-axis machining centre (BAZ-1)

### K03 Bearing plate

- Quantity: 2
- Material: EN AW-5754
- Dimensions: Bounding dimensions 126 × 59 × 10
- Mass per piece: 0.1938 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Drilling: 3-axis machining centre (BAZ-1)

### K04 Carriage plate

- Quantity: 1
- Material: EN AW-5754
- Dimensions: Plate 10 mm, blank 124 × 120
- Mass per piece: 0.3925 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Drilling: 3-axis machining centre (BAZ-1)

### K05 Nut bracket

- Quantity: 1
- Material: S235JR
- Dimensions: Sheet 3 mm, blank 52.6 × 40, 1 bends
- Mass per piece: 0.0461 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 50 t, 1.25 m (BEND-1)

## Use and assembly

From the parts library of the project.

- K08 Stepper motor NEMA 17, 0.59 Nm (17HS19-2004S1): Drives the trapezoidal lead screw through the coupling. Put against the motor plate from outside, four M3 screws from inside, screw-in depth at most 4.5 mm. Do not load the shaft axially.
- K09 Shaft coupling 5 to 8 mm (COUPLING-5X8): Connects motor shaft and lead screw and compensates small misalignments. First onto the lead screw, then insert the motor. Leave a gap between the shaft ends, tighten the clamping screws last.
- K10 Flange bearing KFL08 (KFL08): Supports the lead screw at both ends. Screw both bearings on loosely, insert the lead screw, align, then tighten. Fix only one bearing axially with the set screws, the other one stays lose.
- K11 Shaft support with flange SHF8 (SHF8): Holds the ends of the guide shafts on the bearing plates. First align and clamp one shaft, then set the second one parallel by moving the carriage.
- K12 Linear bearing unit SC8UU (SC8UU): Guides the carriage on the two shafts. Do not push onto the shaft at an angle, otherwise balls fall out. Only tighten after aligning both shafts.
- K13 Flange nut Tr8×8, 4-start (TR8X8-NUT): Converts the rotation of the lead screw into the feed of the carriage. Loosely on the bracket at first, move the carriage by hand over the whole travel, then tighten.

## Purchased parts

| Part | Description | Article number | Qty | Material |
|---|---|---|---|---|
| K06 | Guide shaft 8 h6, cut | – | 2 | Cf53, hardened |
| K07 | Trapezoidal lead screw Tr8×8, cut | – | 1 | 1.4301 |
| K08 | Stepper motor | 17HS19-2004S1 | 1 | Mixed |
| K09 | Coupling | COUPLING-5X8 | 1 | Aluminium |
| K10 | Flange bearing | KFL08 | 2 | Die-cast zinc, steel |
| K11 | Shaft support | SHF8 | 4 | Aluminium |
| K12 | Linear bearing | SC8UU | 4 | Aluminium, steel |
| K13 | Flange nut | TR8X8-NUT | 1 | Brass |
