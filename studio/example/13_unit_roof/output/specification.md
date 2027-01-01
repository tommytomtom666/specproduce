# Weather roof for machines

Generated automatically from version 1. Please make changes to the design, not in this file.

Flat roof that rests on the upper edges of a machine, drains to the rear and can have an opening for an air duct

## Requirements

| No. | Requirement | Type | Level | Target | Actual | Result |
|---|---|---|---|---|---|---|
| A-01 | The roof covers the whole machine with an overhang, for short and long, narrow and wide machines | F | System | – | – | met |
| A-02 | The roof has an opening for an air duct whose position the machine gives | F | Subassembly B3 | – | – | met |
| A-03 | No rain gets in through the opening: upstand above the roof | F | Subassembly B3 | >= 80 | 90 | met |
| A-04 | The skirt of the hood reaches below the rim of the sleeve | F | Subassembly B3 | >= 25 | 28 | met |
| A-05 | The roof drains to the rear and air passes below it | F | Subassembly B2 | – | – | met |
| A-06 | The roof sheet does not yield under snow | F | Part K05 | >= 1.5 | 3.54 | met |
| A-07 | The roof sheet sags at most 5 mm under snow | F | Part K05 | <= 5 | 1.145 | met |
| A-08 | Wind pulls with at most 500 N on every screw | F | Subassembly B2 | <= 500 | 112.1 | met |
| A-09 | Parts do not interfere | F | System | <= 1 | 0 | met |
| A-10 | All bent parts comply with the bending rules | F | System | <= 0 | 0 | met |
| A-11 | The roof is tight at joints, screws and opening | F | System | – | – | physical test needed |
| D-roof_length | Length of the machine the roof rests on | F | Subassembly B1, B2 | == 2000 | 2000 | met |
| D-roof_width | Width of the machine the roof rests on | F | Subassembly B1, B2 | == 800 | 800 | met |
| D-bearing_level | Upper edge of the machine to the underside of the rails | F | Subassembly B1, B3 | == 0 | -0 | met |
| D-clear_length | Clear length of the opening | F | Subassembly B1, B2, B3 | == 390 | 390 | met |
| D-clear_width | Clear width of the opening | F | Subassembly B2, B3 | == 596 | 596 | met |
| D-parts | Parts as specified (quantity, bounding dimensions) | W | System | – | – | met |
| RB-01 | Rulebook: Number of rails by width (rails) | F | – | >= 3 | 3 | met |
| RB-04 | Rulebook: Opening clear of the rear end (opening_x) | F | – | <= 1330 | 110 | met |
| RB-05 | Rulebook: Opening clear of the outer rails (opening_width) | F | – | <= 618 | 596 | met |
| RB-06 | Rulebook: Overhang that still fits on the sheet (overhang) | F | – | <= 300 | 100 | met |

## Parameter

| Name | Meaning | Value | from | to | Unit |
|---|---|---|---|---|---|
| `length` | Length of the machine | 2000 | 1500 | 3000 | mm |
| `width` | Width of the machine | 800 | 700 | 1200 | mm |
| `overhang` | Overhang on all sides | 100 | 60 | 200 | mm |
| `slope` | Slope, falls to the rear | 2 | 1.5 | 5 | ° |
| `snow_load` | Snow load | 1.5 | 0.5 | 3 | kN/m² |
| `rails` | Number of rails | 3 | 3 | 4 |  |
| `opening` | Opening for an air duct | 1 | 0 | 1 |  |
| `opening_x` | Front end to the opening | 110 | 80 | 2000 | mm |
| `opening_y` | Front side to the opening | 102 | 80 | 500 | mm |
| `opening_length` | Clear length of the opening | 390 | 250 | 700 | mm |
| `opening_width` | Clear width of the opening | 596 | 300 | 900 | mm |

## Main and interface dimensions

| Main dimension | Meaning | Value | Formula | Used by |
|---|---|---|---|---|
| `roof_length` | Length of the machine the roof rests on | 2000 mm | length | B1, B2 |
| `roof_width` | Width of the machine the roof rests on | 800 mm | width | B1, B2 |
| `bearing_level` | Upper edge of the machine to the underside of the rails | 0 mm | fixed | B1, B3 |
| `clear_length` | Clear length of the opening | 390 mm | opening * opening_length | B1, B2, B3 |
| `clear_width` | Clear width of the opening | 596 mm | opening * opening_width | B2, B3 |

## Assumptions

- The machine carries the roof on its outer edges and can take the middle rails on its top.
- Snow 1.5 kN/m² as a default, wind 0.8 kN/m² with a factor of 1.4 for suction and pressure from below. Both depend on the place of installation.
- The machine has a collar of 60 mm height and 1.5 mm sheet around its own opening, if it wants one.
- All limits are general guide values.

## Notes

- Not included: screws, sealing tape, bird screen and damper in the opening, side walls.
- The top of the hood is drawn level, cross-break it slightly in production.
- No proof of stability for a certain place.

## Made parts

The machine park still contains sample values. Workstations and times are therefore only an illustration.

### K01 Front rail

- Quantity: 1
- Material: DX51D+Z275
- Dimensions: Sheet 2 mm, blank 1980 × 124, 2 bends
- Mass per piece: 3.87 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 170 t, 3 m (BEND-2)

### K02 Middle rail

- Quantity: 1
- Material: DX51D+Z275
- Dimensions: Sheet 2 mm, blank 1430 × 110.9, 2 bends
- Mass per piece: 2.501 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 170 t, 3 m (BEND-2)

### K03 Rear rail

- Quantity: 1
- Material: DX51D+Z275
- Dimensions: Sheet 2 mm, blank 1980 × 97.8, 2 bends
- Mass per piece: 3.056 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 170 t, 3 m (BEND-2)

### K05 Roof sheet

- Quantity: 1
- Material: DX51D+Z275
- Dimensions: Sheet 2 mm, blank 2272.8 × 1073.4, 4 bends
- Mass per piece: 34.27 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 170 t, 3 m (BEND-2)

### K08 Upstand

- Quantity: 1
- Material: DX51D+Z275
- Dimensions: Bounding dimensions 699 × 493 × 112.6
- Mass per piece: 4.599 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 50 t, 1.25 m (BEND-1)
- Welding: Welding station MAG and TIG (WELD-1)

### K09 Sleeve

- Quantity: 1
- Material: DX51D+Z275
- Dimensions: Bounding dimensions 623 × 417 × 164
- Mass per piece: 4.087 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 50 t, 1.25 m (BEND-1)
- Welding: Welding station MAG and TIG (WELD-1)

### K10 Rain hood

- Quantity: 1
- Material: DX51D+Z275
- Dimensions: Sheet 2 mm, blank 1159.8 × 953.8, 4 bends
- Mass per piece: 15.96 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 50 t, 1.25 m (BEND-1)

### K11 Hood bracket

- Quantity: 4
- Material: DX51D+Z275
- Dimensions: Sheet 3 mm, blank 214.6 × 40, 1 bends
- Mass per piece: 0.201 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 50 t, 1.25 m (BEND-1)

## Purchased parts

| Part | Description | Article number | Qty | Material |
|---|---|---|---|---|
| K04 | Rail seal | – | 3 | EPDM |
