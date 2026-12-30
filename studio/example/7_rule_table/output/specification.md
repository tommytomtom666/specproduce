# Rope cross table with rulebook

Generated automatically from version 1. Please make changes to the design, not in this file.

Build a table from pressed panels that is stabilised by visibly tensioned climbing ropes, with a saw alone.

## Requirements

| No. | Requirement | Type | Level | Target | Actual | Result |
|---|---|---|---|---|---|---|
| A-01 | Only pressed panels and climbing rope, no screws, no glue | F | System | – | – | check visually |
| A-02 | Only saw cuts from the panel edge, no drilling and no cut-out within the surface | F | System | == 0 | 0 | met |
| A-03 | Parts do not interfere | F | System | <= 1 | 0 | met |
| A-04 | Does not tip when 75 kg sit on the table end | M | System | >= 75 | 79.47 | met |
| A-05 | 50 kg on the long edge: safety against fracture at least 2 | M | Subassembly B2 | >= 2 | 3.36 | met |
| A-06 | 50 kg on the long edge: at most 5 mm deformation | W | Subassembly B2 | <= 5 | 6.846 | violated |
| A-07 | Ropes visibly stabilise the table: crosses alone hold 100 N lengthwise with at most 15 mm of travel | F | Subassembly B3 | <= 15 | 13.04 | met |
| A-08 | Every part fits on the raw panel | F | System | == 0 | 0 | met |
| A-09 | Legroom between the sides at least 600 mm | W | Subassembly B1 | >= 600 | 882 | met |
| A-10 | Everything from one raw panel | W | System | <= 1 | 1 | met |
| A-11 | At most 20 m of rope | W | Part K05 | <= 20 | 13.28 | met |
| A-12 | The rope protrudes at most 13 mm above the table surface | W | Part K05 | <= 13 | 10.5 | met |
| D-top_underside | Floor to the underside of the table top | F | Subassembly B1, B2 | == 721 | 721 | met |
| D-side_height | Floor to the upper edge of the sides, on which the top rests | F | Subassembly B1, B2 | == 721 | 721 | met |
| D-side_clear_width | Clear width between the two sides, inner face to inner face | F | Subassembly B1, B2, B3 | == 882 | 882 | met |
| D-lashing_notch | Floor to the upper edge of the side notch that holds the top lashing | F | Subassembly B1, B3 | == 631 | 631 | met |
| D-parts | Parts as specified (quantity, bounding dimensions) | W | System | – | – | met |
| RB-07 | Rulebook: Heaviest wooden part (heaviest_part_kg) | F | – | <= 25 | 9.44 | met |

## Parameter

| Name | Meaning | Value | from | to | Unit |
|---|---|---|---|---|---|
| `length` | Table length | 1200 | 800 | 2400 | mm |
| `width` | Table width | 640 | 500 | 900 | mm |
| `height` | Table height | 740 | 450 | 1100 | mm |
| `thickness` | Panel thickness | 19 | 16 | 28 | mm |
| `overhang` | Overhang of the top beyond the side | 140 | 80 | 250 | mm |
| `web_height` | Height of the web | 200 | 160 | 300 | mm |
| `web_end` | Web protrudes beyond the side | 70 | 50 | 75 | mm |
| `slot_clearance` | Clearance in the slot | 1 | 0.5 | 1.5 | mm |
| `rope_d` | Rope diameter | 10 | 8 | 12 | mm |
| `centre_supports` | Centre supports | 0 | 0 | 2 |  |
| `panel_parts` | Parts of the table top | 1 | 1 | 2 |  |
| `crosses` | Rope crosses: 1 back only, 2 front and back | 1 | 1 | 2 |  |
| `turns` | Turns per corner | 2 | 1 | 3 |  |
| `spread` | Distance between the two rope notches | 80 | 60 | 120 | mm |
| `rope_deep` | Rope notch of the side below the top | 90 | 60 | 120 | mm |
| `plate_l` | Raw panel length | 2500 | 1500 | 2800 | mm |
| `plate_b` | Raw panel width | 1250 | 600 | 2070 | mm |

## Main and interface dimensions

| Main dimension | Meaning | Value | Formula | Used by |
|---|---|---|---|---|
| `top_underside` | Floor to the underside of the table top | 721 mm | height - thickness | B1, B2 |
| `side_height` | Floor to the upper edge of the sides, on which the top rests | 721 mm | top_underside | B1, B2 |
| `side_clear_width` | Clear width between the two sides, inner face to inner face | 882 mm | length - 2 * overhang - 2 * thickness | B1, B2, B3 |
| `lashing_notch` | Floor to the upper edge of the side notch that holds the top lashing | 631 mm | max(height - thickness - rope_deep, 245 + 2 * thickness + 2 * slot_clearance + 5 * rope_d) | B1, B3 |

## Assumptions

- Table size 1200 x 640 x 740 mm. 640 mm width so that all parts come from one raw panel
- Raw panel 2500 x 1250 x 19 mm, chipboard P2 with 650 kg/m³
- Bending strength 11 MPa and modulus of elasticity 1600 MPa for 13 to 20 mm, thicker panels correspondingly less, from a Kronospan data sheet for P2 chipboard. The grade of the panel at hand is unknown
- Rope 10 mm in diameter, density estimated at 900 kg/m³
- The saw is a jigsaw with a kerf of about 3 mm. A handsaw also works, then chisel out the bottom of the notch or saw it away in several cuts
- 1 m of rope per piece for knots and tensioning loop
- Rope stretches by 10 % at 80 kg, the maximum for single ropes to EN 892. Old ropes differ
- One cross sits at the back so that there is room for the legs at the front
- Loads: 50 kg on the edge, 75 kg at the table end
- Claude assumed all limits in the rulebook and justified them with FEM or calculation where possible

## Notes

- A climbing rope that has been cut up must never be used for climbing again. Only use a retired rope.
- Dynamic climbing rope stretches. If it goes slack, the table wobbles. Retension after a few days.
- Pressed board swells when wet: use indoors only, seal cut edges with wax or varnish.
- Wear a dust mask and safety glasses when sawing.
- Knots and rope ends are not modelled.
- A second rope cross at the front and a centre support cost legroom.

## Made parts

The machine park still contains sample values. Workstations and times are therefore only an illustration.

### K01 Table top

- Quantity: 1
- Material: Chipboard P2
- Dimensions: Plate 19 mm, blank 1200 × 640
- Mass per piece: 9.44 kg
- Sawing: Jigsaw at the workbench (HAND-1)

### K02 Side

- Quantity: 2
- Material: Chipboard P2
- Dimensions: Plate 19 mm, blank 721 × 640
- Mass per piece: 5.471 kg
- Sawing: Jigsaw at the workbench (HAND-1)

### K03 Web

- Quantity: 1
- Material: Chipboard P2
- Dimensions: Plate 19 mm, blank 1060 × 200
- Mass per piece: 2.569 kg
- Sawing: Jigsaw at the workbench (HAND-1)

### K04 Strut

- Quantity: 1
- Material: Chipboard P2
- Dimensions: Plate 19 mm, blank 1020 × 100
- Mass per piece: 1.235 kg
- Sawing: Jigsaw at the workbench (HAND-1)

## Purchased parts

| Part | Description | Article number | Qty | Material |
|---|---|---|---|---|
| K05 | Top lashing, turn | – | 8 | Climbing rope polyamide |
| K06 | Cross rope | – | 2 | Climbing rope polyamide |
