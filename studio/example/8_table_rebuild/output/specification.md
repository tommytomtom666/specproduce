# Table from STEP and DXF

Generated automatically from version 1. Please make changes to the design, not in this file.

The finished rope cross table can be adjusted in length, width, height and material without its joints falling apart.

## Requirements

| No. | Requirement | Type | Level | Target | Actual | Result |
|---|---|---|---|---|---|---|
| A1 | All parts fit into each other without collision | F | System | <= 1 | 0 | met |
| A2 | Top edge of the table top at most 800 mm | F | System | <= 800 | 740 | met |
| A3 | Legroom under the web at least 200 mm | M | System | >= 200 | 521 | met |
| A4 | The rope stays below 20 m | W | System | <= 20 | 7.278 | met |
| A5 | Sides stand far enough apart for a chair to fit in between | M | Subassembly B1 | >= 400 | 882 | met |
| A6 | Ropes lie in their notches and do not float | F | Subassembly B2 | – | – | check visually |
| D-side_clear_width | Clear width between the two sides, inner face to inner face | F | Subassembly B1, B2 | == 882 | 882 | met |
| D-side_height | Floor to the upper edge of the sides, reference for all rope notches | F | Subassembly B1, B2 | == 721 | 721 | met |
| D-lashing_notch | Floor to the upper edge of the side notch that holds the top lashing | F | Subassembly B1, B2 | == 631 | 631 | met |
| D-parts | Parts as specified (quantity, bounding dimensions) | W | System | – | – | met |
| O-0 | Same number of bodies as in the original (15) | F | System | – | – | met |
| O-K01 | Table top: shape and position as in the original | F | Part K01 | <= 0.1 | 0 | met |
| O-K02 | Side: shape and position as in the original | F | Part K02 | <= 0.1 | 0 | met |
| O-K03 | Web: shape and position as in the original | F | Part K03 | <= 0.1 | 0 | met |
| O-K04 | Strut: shape and position as in the original | F | Part K04 | <= 0.1 | 0 | met |
| O-K05 | Top lashing, turn: shape and position as in the original | F | Part K05 | <= 0.1 | 0 | met |
| O-K06 | Cross rope: shape and position as in the original | F | Part K06 | <= 0.1 | 0 | met |

## Parameter

| Name | Meaning | Value | from | to | Unit |
|---|---|---|---|---|---|
| `length` | Length of the table top | 1200 | 800 | 2000 | mm |
| `width` | Width of the table top | 640 | 500 | 900 | mm |
| `height` | Table height | 740 | 450 | 800 | mm |
| `overhang` | Overhang of the top beyond the side | 140 | 90 | 220 | mm |
| `panel_thickness` | Thickness of the pressed panel | 19 | 16 | 25 | mm |
| `rope_d` | Diameter of the rope | 10 | 8 | 14 | mm |
| `web_height` | Height of the web | 200 | 140 | 260 | mm |
| `strut_depth` | Depth of the strut | 100 | 80 | 140 | mm |
| `centre_supports` | Support in the table centre | 0 | 0 | 1 | pcs |
| `rope_crosses` | Rope crosses, one or on both long sides | 1 | 1 | 2 | pcs |

## Main and interface dimensions

| Main dimension | Meaning | Value | Formula | Used by |
|---|---|---|---|---|
| `side_clear_width` | Clear width between the two sides, inner face to inner face | 882 mm | length - 2 * overhang - 2 * panel_thickness | B1, B2 |
| `side_height` | Floor to the upper edge of the sides, reference for all rope notches | 721 mm | height - panel_thickness | B1, B2 |
| `lashing_notch` | Floor to the upper edge of the side notch that holds the top lashing | 631 mm | side_height - 96.5 + (rope_d + 3) / 2 | B1, B2 |

## Assumptions

- Which dimensions drive and which grow along is not in STEP and DXF. This division was chosen.
- Slot equals panel thickness plus 1 mm, notch equals rope plus 3 mm, notch depth equals twice the rope plus 15 mm. These formulas are right for the original, at other dimensions they are assumed.
- Feet, height of the strut and position of the notches below the top edge of the sides stay the same at every size.
- Densities from the mass in the title block and the measured volume: chipboard 650, rope 900 kg/m³.
- All limits of the controls are chosen so that the model stays buildable.
- Centre support and second rope cross do not exist on the original. They were added for larger tables and are switched off for the original.

## Notes

- Loads are not in STEP and DXF. The limits of the rules come from the rulebook and are assumptions.

## Made parts

The machine park still contains sample values. Workstations and times are therefore only an illustration.

### K01 Table top

- Quantity: 1
- Material: Chipboard P2
- Dimensions: Plate 19 mm, blank 1200 × 640
- Mass per piece: 9.44 kg
- Water jet cutting: Subcontracting (EXTERNAL)

### K02 Side

- Quantity: 2
- Material: Chipboard P2
- Dimensions: Plate 19 mm, blank 721 × 640
- Mass per piece: 5.471 kg
- Water jet cutting: Subcontracting (EXTERNAL)

### K03 Web

- Quantity: 1
- Material: Chipboard P2
- Dimensions: Plate 19 mm, blank 1060 × 200
- Mass per piece: 2.569 kg
- Water jet cutting: Subcontracting (EXTERNAL)

### K04 Strut

- Quantity: 1
- Material: Chipboard P2
- Dimensions: Plate 19 mm, blank 1020 × 100
- Mass per piece: 1.235 kg
- Water jet cutting: Subcontracting (EXTERNAL)

## Purchased parts

| Part | Description | Article number | Qty | Material |
|---|---|---|---|---|
| K05 | Top lashing, turn | – | 8 | Climbing rope polyamide |
| K06 | Cross rope | – | 2 | Climbing rope polyamide |
