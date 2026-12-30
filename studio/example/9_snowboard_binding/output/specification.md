# Snowboard strap binding

Generated automatically from version 2. Please make changes to the design, not in this file.

Holds the boot on the board, transfers steering forces at once and opens quickly with two ratchets

## Requirements

| No. | Requirement | Type | Level | Target | Actual | Result |
|---|---|---|---|---|---|---|
| A-01 | Fits boards with the 4 x 4 screw pattern | F | System | == 40 | 40 | met |
| A-02 | Stance angle can be set on the disc | F | System | == 15 | 15 | met |
| A-03 | Two straps hold instep and toes, a highback supports the lower leg | F | System | – | – | check visually |
| A-04 | No interference between the parts | F | System | <= 1 | 0 | met |
| A-05 | The whole binding is light | W | System | <= 1.2 | 0.9352 | met |
| A-06 | The disc clamps the foot holder and does not rest on the board | F | Subassembly B1 | >= 0.3 | 0.5 | met |
| A-07 | Boots up to 108 mm wide fit between the side walls | F | Subassembly B2 | >= 108 | 112 | met |
| A-08 | Foot holder withstands the pull of the ankle strap | F | Part K03 | >= 2.5 | 17.25 | met |
| A-09 | Foot holder stays stiff so that steering is direct | F | Part K03 | <= 1.5 | 0.4486 | met |
| A-10 | Highback reaches the calf | F | Subassembly B3 | >= 240 | 280 | met |
| A-11 | The boot fits under the open ankle strap | F | Subassembly B4 | >= 110 | 125.2 | met |
| A-12 | Ratchets hold and open at -20 °C with gloves | F | Subassembly B4 | – | – | physical test needed |
| A-13 | With cut-outs the foot holder is clearly lighter and keeps webs that can be moulded | F | Subassembly B2 | – | – | met |
| D-seat_diameter | Diameter of the recess for the disc in the sole plate | F | Subassembly B1, B2 | == 92 | 92 | met |
| D-clear_width | Between the inner faces of the side walls | F | Subassembly B2, B4 | == 112 | 112 | met |
| D-holder_width | Between the outer faces of the side walls | F | Subassembly B2, B3, B4 | == 124 | 124 | met |
| D-wall_top | From the board to the upper edge of the side walls at the heel | F | Subassembly B2, B3, B4 | == 88 | 88 | met |
| D-parts | Parts as specified (quantity, bounding dimensions) | W | System | – | – | met |

## Parameter

| Name | Meaning | Value | from | to | Unit |
|---|---|---|---|---|---|
| `base_length` | Length of the foot holder | 230 | 215 | 270 | mm |
| `inner_width` | Clear width for the boot | 112 | 104 | 130 | mm |
| `wall_height` | Height of the side walls at the heel | 88 | 76 | 105 | mm |
| `wall_t` | Thickness of the side walls | 6 | 5 | 8 | mm |
| `highback_height` | Height of the highback above the walls | 190 | 150 | 230 | mm |
| `forward_lean` | Forward lean of the highback | 12 | 0 | 25 | ° |
| `stance_angle` | Stance angle on the board | 15 | -30 | 30 | ° |
| `strap_force` | Design force of the ankle strap per side | 500 | 300 | 800 | N |
| `cutouts` | Cut-outs in the foot holder | 0 | 0 | 1 |  |
| `cutout_count` | Cut-outs per side wall | 4 | 2 | 5 |  |
| `cutout_web` | Width of the webs between the cut-outs | 9 | 8 | 14 | mm |

## Main and interface dimensions

| Main dimension | Meaning | Value | Formula | Used by |
|---|---|---|---|---|
| `seat_diameter` | Diameter of the recess for the disc in the sole plate | 92 mm | fixed | B1, B2 |
| `clear_width` | Between the inner faces of the side walls | 112 mm | inner_width | B2, B4 |
| `holder_width` | Between the outer faces of the side walls | 124 mm | inner_width + 2 * wall_t | B2, B3, B4 |
| `wall_top` | From the board to the upper edge of the side walls at the heel | 88 mm | wall_height | B2, B3, B4 |

## Assumptions

- Boot width 108 mm, that is about EU 42 to 44.
- Design force of the ankle strap 500 N per side, highback 500 N in total. No values for falls and jumps.
- PA6 GF30 conditioned: E = 6000 N/mm², strength 90 N/mm².
- The mounting disc fits the 4 x 4 pattern only. Channel and 3D pattern need another disc.
- Cut-outs: webs of 9 mm. Snow may get in from the side, the footbed lies above the windows.

## Notes

- This is a demonstration of the app, not a tested sports device. A binding needs load tests, also in the cold.
- Teeth between disc and foot holder, ratchet mechanism and padding of the straps are not modelled.
- Strength with cut-outs is only proven once a version with cut-outs is built, because FEM runs with the chosen dimensions.

## Made parts

The machine park still contains sample values. Workstations and times are therefore only an illustration.

### K01 Disc

- Quantity: 1
- Material: PA6 GF30
- Dimensions: Bounding dimensions 90 × 90 × 7.5
- Mass per piece: 0.053 kg
- Injection moulding: Subcontracting (EXTERNAL)

### K03 Foot holder

- Quantity: 1
- Material: PA6 GF30
- Dimensions: Bounding dimensions 230 × 124 × 88
- Mass per piece: 0.47 kg
- Injection moulding: Subcontracting (EXTERNAL)

### K04 Heel hoop

- Quantity: 1
- Material: EN AW-6061 T6
- Dimensions: Bounding dimensions 134 × 122 × 22
- Mass per piece: 0.0902 kg
- Sawing: Double mitre saw (SAW-1)
- Drilling: 3-axis machining centre (BAZ-1)
- Bending: Press brake 50 t, 1.25 m (BEND-1)

### K06 Footbed

- Quantity: 1
- Material: EVA
- Dimensions: Plate 6 mm, blank 224 × 110
- Mass per piece: 0.0176 kg
- Stamping and bending: Subcontracting (EXTERNAL)

### K07 Highback

- Quantity: 1
- Material: PA12
- Dimensions: Bounding dimensions 222 × 118.8 × 61.7
- Mass per piece: 0.1019 kg
- Injection moulding: Subcontracting (EXTERNAL)

### K09 Ankle strap

- Quantity: 1
- Material: TPU
- Dimensions: Bounding dimensions 132 × 114.7 × 84.7
- Mass per piece: 0.061 kg
- Injection moulding: Subcontracting (EXTERNAL)

### K10 Toe strap

- Quantity: 1
- Material: TPU
- Dimensions: Bounding dimensions 132 × 72 × 34
- Mass per piece: 0.037 kg
- Injection moulding: Subcontracting (EXTERNAL)

## Purchased parts

| Part | Description | Article number | Qty | Material |
|---|---|---|---|---|
| K02 | Disc screw M6 x 12 | – | 4 | A2-70 |
| K05 | Hoop screw M6 | – | 4 | A2-70 |
| K08 | Highback screw M6 | – | 2 | A2-70 |
| K11 | Strap screw M6 | – | 4 | A2-70 |
| K12 | Ratchet | – | 2 | EN AW-6061 T6 |
