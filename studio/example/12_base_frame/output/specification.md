# Base frame for machines

Generated automatically from version 1. Please make changes to the design, not in this file.

Base frame that carries a machine on its edges and under two supports, stands on feet and can be lifted by crane

## Requirements

| No. | Requirement | Type | Level | Target | Actual | Result |
|---|---|---|---|---|---|---|
| A-01 | The rails lie flush under the long edges, for narrow and wide machines | F | System | – | – | met |
| A-02 | No interference of the parts | F | System | <= 1 | 0 | met |
| A-03 | All bent parts comply with the bending rules | F | System | <= 0 | 0 | met |
| A-04 | Side rail during crane lifting at 2 g: safety against yielding | F | Part K01 | >= 2 | 2.62 | met |
| A-05 | Each foot carries at most 2000 N, including 50 % for uneven ground | F | Subassembly B2 | <= 2000 | 1104 | met |
| A-06 | The rail sags at most 1 mm between two feet | F | Part K01 | <= 1 | 0.4078 | met |
| A-07 | The frame can also be ordered without feet, for a flat floor | F | Subassembly B2 | – | – | met |
| A-08 | The cross members stand under the supports of the machine | F | Subassembly B1 | – | – | met |
| A-09 | Lifting by crane is tested once with 1.25 times the load | F | System | – | – | physical test needed |
| D-frame_length | Outer length of the rails | F | Subassembly B1, B2 | == 2000 | 2000 | met |
| D-bearing_level | Underside of the rail to the surface on which the machine rests | F | Subassembly B1 | == 125 | 125 | met |
| D-cross_member_1 | Front end to the centre of the first cross member | F | Subassembly B1 | == 620 | 620 | met |
| D-cross_member_2 | Front end to the centre of the second cross member | F | Subassembly B1 | == 1180 | 1180 | met |
| D-frame_width | Outer width over both rails | F | Subassembly B1, B2 | == 800 | 800 | met |
| D-parts | Parts as specified (quantity, bounding dimensions) | W | System | – | – | met |
| RB-02 | Rulebook: Number of feet by weight (feet_per_side) | F | – | >= 2 | 2 | met |

## Parameter

| Name | Meaning | Value | from | to | Unit |
|---|---|---|---|---|---|
| `length` | Length of the machine | 2000 | 1500 | 3000 | mm |
| `width` | Width of the machine | 800 | 700 | 1200 | mm |
| `height` | Height of the frame without feet | 120 | 100 | 200 | mm |
| `support_1` | First support of the machine from the front end | 620 | 500 | 1400 | mm |
| `support_2` | Second support of the machine from the front end | 1180 | 900 | 2200 | mm |
| `load` | Weight of the machine | 300 | 100 | 1000 | kg |
| `rail_thickness` | Sheet thickness of the rails | 3 | 3 | 6 | mm |
| `feet` | Levelling feet | 1 | 0 | 1 |  |
| `feet_per_side` | Feet per side | 2 | 2 | 4 |  |

## Main and interface dimensions

| Main dimension | Meaning | Value | Formula | Used by |
|---|---|---|---|---|
| `frame_length` | Outer length of the rails | 2000 mm | length | B1, B2 |
| `bearing_level` | Underside of the rail to the surface on which the machine rests | 125 mm | height + 5 | B1 |
| `cross_member_1` | Front end to the centre of the first cross member | 620 mm | support_1 | B1 |
| `cross_member_2` | Front end to the centre of the second cross member | 1180 mm | support_2 | B1 |
| `frame_width` | Outer width over both rails | 800 mm | width | B1, B2 |

## Assumptions

- Flat floor or even supports under the feet.
- The machine spreads its weight evenly over both rails.
- Lifting with two tubes and a spreader, 2 g for jerks.
- All sheet thicknesses and limits are general guide values.

## Notes

- Not included: screws between machine and lugs, lifting tubes, earthing.
- Welds are not calculated. The safety factor of 2 is meant to cover them, a welding engineer has to confirm it.
- Foot and tape are placeholders in common sizes.

## Made parts

The machine park still contains sample values. Workstations and times are therefore only an illustration.

### K01 Side rail

- Quantity: 2
- Material: S235JR, galvanised
- Dimensions: Sheet 3 mm, blank 2000 × 209.2, 2 bends
- Mass per piece: 9.828 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 170 t, 3 m (BEND-2)

### K02 End cross member

- Quantity: 2
- Material: S235JR, galvanised
- Dimensions: Sheet 3 mm, blank 788 × 183.2, 2 bends
- Mass per piece: 3.415 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 50 t, 1.25 m (BEND-1)

### K03 Cross member under support

- Quantity: 2
- Material: S235JR, galvanised
- Dimensions: Sheet 3 mm, blank 788 × 183.2, 2 bends
- Mass per piece: 3.415 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 50 t, 1.25 m (BEND-1)

### K05 Lug

- Quantity: 4
- Material: S235JR, galvanised
- Dimensions: Plate 3 mm, blank 70 × 60
- Mass per piece: 0.0989 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)

## Use and assembly

From the parts library of the project.

- K06 Levelling foot 50, M12 × 60 (DUMMY-3001): Levels the base frame on an uneven floor. Screw into the lower flange, level the frame, then tighten the lock nut.

## Purchased parts

| Part | Description | Article number | Qty | Material |
|---|---|---|---|---|
| K04 | Sealing tape | – | 4 | EPDM |
| K06 | Levelling foot | DUMMY-3001 | 4 | Mixed |
