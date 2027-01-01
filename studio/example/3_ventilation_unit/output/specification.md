# Ventilation unit 2500 m³/h

Generated automatically from version 4. Please make changes to the design, not in this file.

Ventilation unit that filters, heats and moves 2500 m³/h, with maintenance doors and thermally broken frame

## Requirements

| No. | Requirement | Type | Level | Target | Actual | Result |
|---|---|---|---|---|---|---|
| A-01 | Filter, heat exchanger and fan are installed in this order | F | System | – | – | check visually |
| A-02 | Doors for opening the filter and fan section | F | Subassembly B3 | >= 2 | 2 | met |
| A-03 | Frame thermally broken: metal inside and outside do not touch anywhere | F | Subassembly B1 | >= 4 | 5 | met |
| A-04 | Thermal bridging factor kb at the corner profile | F | Subassembly B1 | >= 0.75 | 0.929 | met |
| A-05 | Production drawings for all made parts, sheets with flat pattern | F | System | – | – | check visually |
| A-06 | All bent parts comply with the bending rules | F | System | <= 0 | 0 | met |
| A-07 | No interference of the parts | F | System | <= 1 | 0 | met |
| A-08 | Air velocity at the filter in m/s | F | Subassembly B4 | <= 2.5 | 1.982 | met |
| A-09 | Air velocity at the heat exchanger in m/s | F | Subassembly B5 | <= 2.5 | 2.214 | met |
| A-10 | Post bends at most 4 mm/m at 1000 Pa, i.e. 2.7 mm at 680 mm | F | Subassembly B1 | <= 2.7 | 0.0647 | met |
| A-11 | Post at 1000 Pa: safety against yielding | F | Subassembly B1 | >= 1.5 | 36.17 | met |
| A-12 | Motor bracket at 2 g: safety against yielding | F | Part K52 | >= 2 | 2.82 | met |
| A-13 | Side rail during crane lifting at 2 g: safety against yielding | F | Part K35 | >= 2 | 2.5 | met |
| A-14 | Filter door opens at least 90 degrees with 20 N of hand force | F | Subassembly B3 | >= 90 | 101.3 | met |
| A-15 | Filter door does not hit anything when opening | F | Subassembly B3 | <= 1 | 0 | met |
| A-16 | Force per hinge in N | F | Subassembly B3 | <= 500 | 90.6 | met |
| A-17 | Vibration force in the dampers at most 20 % of the unbalance force of 6.3 N | F | Subassembly B6 | <= 1.27 | 0.496 | met |
| A-18 | Filter can be pulled out through the door: clearance in height | F | Subassembly B4 | >= 20 | 52 | met |
| A-19 | Filter can be pulled out through the door: clearance in width | F | Subassembly B4 | >= 20 | 202 | met |
| A-20 | Casing fits on a pallet 800 mm wide plus fittings | W | System | <= 900 | 863 | met |
| A-21 | Casing airtight to the desired tightness class | F | Subassembly B2 | – | – | physical test needed |
| A-22 | On a weatherproof unit a flat roof covers the whole casing with an overhang | F | Subassembly B7 | – | – | met |
| A-23 | The roof drains to the rear and is ventilated from below | F | Subassembly B7 | – | – | met |
| A-24 | The roof sheet carries the snow load and does not lift off in the wind | F | Subassembly B7 | – | – | met |
| A-25 | With intake on top the air enters through ceiling and roof, the end panel at the inlet is closed | F | Subassembly B8 | – | – | met |
| A-26 | No rain gets in through the opening in the roof | F | Subassembly B8 | – | – | met |
| A-27 | The unit can be delivered without its base frame, to stand on a separate one | F | Subassembly B1 | – | – | met |
| D-casing_length | Outer length of the casing without duct connection frames | F | Subassembly B1, B2, B3, B7 | == 2000 | 2000 | met |
| D-filter_post | Front end of the casing to the centre of the post between filter and coil section | F | Subassembly B1, B2, B3, B4, B5, B8 | == 620 | 620 | met |
| D-fan_post | Front end of the casing to the centre of the post between coil and fan section | F | Subassembly B1, B2, B3, B5, B6 | == 1180 | 1180 | met |
| D-clear_width | Clear width inside, from inner sheet to inner sheet | F | Subassembly B1, B2, B4, B5, B6 | == 700 | 700 | met |
| D-partition_width | Width of filter wall, coil wall and fan wall, leaves 7 mm on each side for the sealing strip | F | Subassembly B1, B4, B5, B6 | == 686 | 686 | met |
| D-parts | Parts as specified (quantity, bounding dimensions) | W | System | – | – | met |

## Parameter

| Name | Meaning | Value | from | to | Unit |
|---|---|---|---|---|---|
| `l_filter` | Length of filter section | 620 | 600 | 800 | mm |
| `l_register` | Length of coil section | 560 | 520 | 700 | mm |
| `l_fan` | Length of fan section | 820 | 790 | 1100 | mm |
| `cross_section` | Width and height of the casing | 800 | 800 | 1000 | mm |
| `base_frame_h` | Height of base frame | 100 | 90 | 160 | mm |
| `air_volume_m3h` | Air volume | 2500 | 1000 | 2800 | m³/h |
| `weatherproof` | Weatherproof with flat roof | 0 | 0 | 1 |  |
| `roof_overhang` | Overhang of the roof on all sides | 100 | 60 | 200 | mm |
| `roof_slope` | Slope of the roof, falls to the rear | 2 | 1.5 | 5 | ° |
| `snow_load` | Snow load on the roof | 1.5 | 0.5 | 2 | kN/m² |
| `top_intake` | Intake on top, air enters through the ceiling | 0 | 0 | 1 |  |
| `intake_length` | Length of the intake chamber in front of the filter | 400 | 360 | 600 | mm |
| `own_base_frame` | With its own base frame | 1 | 0 | 1 |  |

## Main and interface dimensions

| Main dimension | Meaning | Value | Formula | Used by |
|---|---|---|---|---|
| `casing_length` | Outer length of the casing without duct connection frames | 2000 mm | filter_post + l_register + l_fan | B1, B2, B3, B7 |
| `filter_post` | Front end of the casing to the centre of the post between filter and coil section | 620 mm | l_filter + top_intake * intake_length | B1, B2, B3, B4, B5, B8 |
| `fan_post` | Front end of the casing to the centre of the post between coil and fan section | 1180 mm | filter_post + l_register | B1, B2, B3, B5, B6 |
| `clear_width` | Clear width inside, from inner sheet to inner sheet | 700 mm | cross_section - 100 | B1, B2, B4, B5, B6 |
| `partition_width` | Width of filter wall, coil wall and fan wall, leaves 7 mm on each side for the sealing strip | 686 mm | clear_width - 14 | B1, B4, B5, B6 |

## Assumptions

- Air volume 2500 m³/h, unit size 2000 × 800 × 800 mm plus 100 mm base frame. You had not given any values.
- Test pressure 1000 Pa and limit 4 mm/m assumed as in casing class D1.
- Heating from 0 to 25 °C with water, which gives about 21 kW.
- Pressure rise 550 Pa and overall efficiency 0.55 for the fan.
- Panels 50 mm with mineral wool, sheets 1 mm.
- All purchased parts are placeholders in common sizes, not manufacturer models.
- Material values and bending rules are common guide values from expert knowledge, not backed by data sheets.
- Indoor installation unless weatherproof is chosen. Then the unit gets a flat roof with a slope to the rear.
- Roof: snow 1.5 kN/m² as a default, wind 0.8 kN/m² with a factor of 1.4 for suction and pressure from below. Both depend on the place of installation.
- Intake on top: at most 3.5 m/s in the opening. The unit becomes longer by the intake chamber, the filter section itself stays the same.
- Without its own base frame the unit must not be lifted on its own. It is bolted to the separate base frame first.

## Notes

- Doors on the fan section need access protection: can only be opened with a tool or with a safety switch. Neither is modelled.
- The corners of the bent parts are open. Weld the condensate tray watertight, seal partitions and panels.
- The corner node is drawn as a solid body. For injection moulding it has to be cored out.
- Not included: control, wiring, service switch, screws and rivets, siphon.
- The thermal calculation only looks at the corner profile, not the whole unit. Doors, corners and penetrations are worse.
- The roof only covers the unit from above. Hoods or grilles for the openings at the ends are not included.
- For outdoor use the seals of doors and panels have to be weather and UV resistant.
- Not included at the intake on top: bird screen, droplet separator, damper. The top of the hood is drawn level, cross-break it slightly in production.

## Made parts

The machine park still contains sample values. Workstations and times are therefore only an illustration.

### K01 Outer profile lengthwise

- Quantity: 4
- Material: EN AW-6060 T66
- Dimensions: 60 × 60, length 1880
- Mass per piece: 2.355 kg
- Sawing: Double mitre saw (SAW-1)

### K02 Outer profile crosswise

- Quantity: 4
- Material: EN AW-6060 T66
- Dimensions: 60 × 60, length 680
- Mass per piece: 0.8519 kg
- Sawing: Double mitre saw (SAW-1)

### K03 Outer profile vertical

- Quantity: 4
- Material: EN AW-6060 T66
- Dimensions: 60 × 60, length 680
- Mass per piece: 0.8519 kg
- Sawing: Double mitre saw (SAW-1)

### K04 Inner profile lengthwise

- Quantity: 4
- Material: EN AW-6060 T66
- Dimensions: 42 × 42, length 1880
- Mass per piece: 1.401 kg
- Sawing: Double mitre saw (SAW-1)

### K05 Inner profile crosswise

- Quantity: 4
- Material: EN AW-6060 T66
- Dimensions: 42 × 42, length 680, with rework
- Mass per piece: 0.4939 kg
- Sawing: Double mitre saw (SAW-1)
- Milling: 3-axis machining centre (BAZ-1)

### K06 Inner profile vertical

- Quantity: 4
- Material: EN AW-6060 T66
- Dimensions: 42 × 42, length 680, with rework
- Mass per piece: 0.5003 kg
- Sawing: Double mitre saw (SAW-1)
- Milling: 3-axis machining centre (BAZ-1)

### K08 Post outside

- Quantity: 4
- Material: EN AW-6060 T66
- Dimensions: 60 × 10, length 680
- Mass per piece: 0.4847 kg
- Sawing: Double mitre saw (SAW-1)

### K09 Post inside

- Quantity: 4
- Material: EN AW-6060 T66
- Dimensions: 96 × 20, length 644
- Mass per piece: 0.6816 kg
- Sawing: Double mitre saw (SAW-1)

### K10 Rail outside

- Quantity: 4
- Material: EN AW-6060 T66
- Dimensions: 60 × 10, length 680
- Mass per piece: 0.4847 kg
- Sawing: Double mitre saw (SAW-1)

### K11 Rail inside

- Quantity: 4
- Material: EN AW-6060 T66
- Dimensions: 96 × 20, length 644
- Mass per piece: 0.6816 kg
- Sawing: Double mitre saw (SAW-1)

### K12 Corner node

- Quantity: 8
- Material: PA6 GF30
- Dimensions: Bounding dimensions 100 × 100 × 100
- Mass per piece: 0.3683 kg
- Injection moulding: Subcontracting (EXTERNAL)

### K13 Post connector

- Quantity: 16
- Material: EN AW-6060
- Dimensions: Plate 14 mm, blank 62 × 35
- Mass per piece: 0.08203 kg
- Milling: 3-axis machining centre (BAZ-1)

### K14 Panel filter section, outer sheet

- Quantity: 3
- Material: DX51D+Z275
- Dimensions: Sheet 1 mm, blank 712.4 × 562.4, 4 bends
- Mass per piece: 3.135 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 50 t, 1.25 m (BEND-1)

### K15 Panel filter section, inner sheet

- Quantity: 3
- Material: DX51D+Z275
- Dimensions: Sheet 1 mm, blank 712.4 × 562.4, 4 bends
- Mass per piece: 3.135 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 50 t, 1.25 m (BEND-1)

### K16 Panel coil section, outer sheet

- Quantity: 3
- Material: DX51D+Z275
- Dimensions: Sheet 1 mm, blank 712.4 × 532.4, 4 bends
- Mass per piece: 2.967 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 50 t, 1.25 m (BEND-1)

### K17 Panel coil section, inner sheet

- Quantity: 3
- Material: DX51D+Z275
- Dimensions: Sheet 1 mm, blank 712.4 × 532.4, 4 bends
- Mass per piece: 2.967 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 50 t, 1.25 m (BEND-1)

### K18 Panel fan section, outer sheet

- Quantity: 3
- Material: DX51D+Z275
- Dimensions: Sheet 1 mm, blank 762.4 × 712.4, 4 bends
- Mass per piece: 4.254 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 50 t, 1.25 m (BEND-1)

### K19 Panel fan section, inner sheet

- Quantity: 3
- Material: DX51D+Z275
- Dimensions: Sheet 1 mm, blank 762.4 × 712.4, 4 bends
- Mass per piece: 4.254 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 50 t, 1.25 m (BEND-1)

### K20 Panel pipe connection, outer sheet

- Quantity: 1
- Material: DX51D+Z275
- Dimensions: Sheet 1 mm, blank 712.4 × 532.4, 4 bends
- Mass per piece: 2.916 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 50 t, 1.25 m (BEND-1)

### K21 Panel pipe connection, inner sheet

- Quantity: 1
- Material: DX51D+Z275
- Dimensions: Sheet 1 mm, blank 712.4 × 532.4, 4 bends
- Mass per piece: 2.916 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 50 t, 1.25 m (BEND-1)

### K22 Filter door, outer sheet

- Quantity: 1
- Material: DX51D+Z275
- Dimensions: Sheet 1 mm, blank 712.4 × 560.4, 4 bends
- Mass per piece: 3.124 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 50 t, 1.25 m (BEND-1)

### K23 Filter door, inner sheet

- Quantity: 1
- Material: DX51D+Z275
- Dimensions: Sheet 1 mm, blank 712.4 × 560.4, 4 bends
- Mass per piece: 3.124 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 50 t, 1.25 m (BEND-1)

### K24 Fan door, outer sheet

- Quantity: 1
- Material: DX51D+Z275
- Dimensions: Sheet 1 mm, blank 760.4 × 712.4, 4 bends
- Mass per piece: 4.243 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 50 t, 1.25 m (BEND-1)

### K25 Fan door, inner sheet

- Quantity: 1
- Material: DX51D+Z275
- Dimensions: Sheet 1 mm, blank 760.4 × 712.4, 4 bends
- Mass per piece: 4.243 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 50 t, 1.25 m (BEND-1)

### K26 End panel, outer sheet

- Quantity: 2
- Material: DX51D+Z275
- Dimensions: Sheet 1 mm, blank 712.4 × 712.4, 4 bends
- Mass per piece: 2.012 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 50 t, 1.25 m (BEND-1)

### K27 End panel, inner sheet

- Quantity: 2
- Material: DX51D+Z275
- Dimensions: Sheet 1 mm, blank 712.4 × 712.4, 4 bends
- Mass per piece: 2.012 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 50 t, 1.25 m (BEND-1)

### K31 Panel clamp

- Quantity: 72
- Article number: DUMMY-2001
- Material: 1.4301
- Dimensions: Plate 3 mm, blank 30 × 29
- Mass per piece: 0.02006 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)

### K35 Base frame side rail

- Quantity: 2
- Material: S235JR, galvanised
- Dimensions: Sheet 3 mm, blank 2000 × 169.2, 2 bends
- Mass per piece: 7.961 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 170 t, 3 m (BEND-2)

### K36 Base frame cross member

- Quantity: 4
- Material: S235JR, galvanised
- Dimensions: Sheet 3 mm, blank 794 × 137.2, 2 bends
- Mass per piece: 2.581 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 50 t, 1.25 m (BEND-1)

### K38 Filter wall

- Quantity: 1
- Material: DX51D+Z275
- Dimensions: Sheet 1.5 mm, blank 730.6 × 730.6, 4 bends
- Mass per piece: 2.436 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 50 t, 1.25 m (BEND-1)

### K39 Filter support

- Quantity: 1
- Material: DX51D+Z275
- Dimensions: Sheet 1.5 mm, blank 640 × 394.6, 2 bends
- Mass per piece: 2.977 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 50 t, 1.25 m (BEND-1)

### K43 Coil wall

- Quantity: 1
- Material: DX51D+Z275
- Dimensions: Sheet 1.5 mm, blank 730.6 × 730.6, 4 bends
- Mass per piece: 2.569 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 50 t, 1.25 m (BEND-1)

### K44 Condensate tray

- Quantity: 1
- Material: 1.4301
- Dimensions: Sheet 1.5 mm, blank 740.6 × 379.6, 4 bends
- Mass per piece: 3.273 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 50 t, 1.25 m (BEND-1)

### K45 Tray support

- Quantity: 2
- Material: DX51D+Z275
- Dimensions: Sheet 1.5 mm, blank 640 × 150.6, 2 bends
- Mass per piece: 1.138 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 50 t, 1.25 m (BEND-1)

### K48 Fan wall

- Quantity: 1
- Material: DX51D+Z275
- Dimensions: Sheet 2 mm, blank 728.8 × 728.8, 4 bends
- Mass per piece: 7.54 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 50 t, 1.25 m (BEND-1)

### K52 Motor bracket

- Quantity: 1
- Material: S235JR, galvanised
- Dimensions: Sheet 3 mm, blank 435.6 × 409.2, 3 bends
- Mass per piece: 3.999 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 50 t, 1.25 m (BEND-1)

### K53 Base plate

- Quantity: 1
- Material: S235JR, galvanised
- Dimensions: Sheet 3 mm, blank 469.2 × 429.2, 4 bends
- Mass per piece: 4.664 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 50 t, 1.25 m (BEND-1)

### K55 Cross member fan

- Quantity: 2
- Material: DX51D+Z275
- Dimensions: Sheet 3 mm, blank 686 × 129.2, 2 bends
- Mass per piece: 2.098 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 50 t, 1.25 m (BEND-1)

### K56 Reveal

- Quantity: 2
- Material: PVC-U
- Dimensions: Bounding dimensions 500 × 500 × 50
- Mass per piece: 0.4175 kg
- Sawing: Double mitre saw (SAW-1)
- Gluing: Assembly station (ASSEMBLY-1)

### K57 Duct connection frame

- Quantity: 2
- Material: DX51D+Z275
- Dimensions: Plate 3 mm, blank 556 × 556
- Mass per piece: 1.393 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)

### K58 Gusset plate

- Quantity: 2
- Material: S235JR, galvanised
- Dimensions: Plate 3 mm, blank 240 × 190
- Mass per piece: 0.6102 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)

## Use and assembly

From the parts library of the project.

- K31 Panel clamp (DUMMY-2001): Holds the fixed panels in the frame from outside without bridging the thermal break. Screw only into the outer profile. Three clamps per panel edge, tighten from the centre outwards.
- K34 Lever latch for doors (DUMMY-1004): Keeps filter door and fan door closed against positive and negative pressure. Only fasten after aligning the door in the hinges. The tongue must overlap the frame by the same amount everywhere.
- K37 Compact filter 592 × 592 × 292 (DUMMY-1001): Filters the supply air ahead of the heat exchanger. Replaced as a wear part through the filter door. Slide in through the filter door from the operating side, seal facing the filter wall, then tighten the four filter clamps. Install it last so that it stays clean during assembly.
- K51 Motor for impeller 355 (DUMMY-1002): Drives the plug fan impeller directly. Sits in the air stream behind the fan wall. Pre-assemble with bracket and base plate outside the unit and insert as one assembly through the fan door. Before connecting, check the gap between impeller and inlet cone.
- K54 Vibration damper 40 × 30 (DUMMY-1003): Isolates the fan assembly from the casing against vibration. Place on the cross members first, then put the fan assembly on top. Hold against it when tightening so that the rubber does not twist.

## Purchased parts

| Part | Description | Article number | Qty | Material |
|---|---|---|---|---|
| K07 | Insulating strip | – | 40 | PA66 GF25 |
| K28 | Insulating core | – | 14 | Mineral wool |
| K29 | Edge strip | – | 14 | PVC-U |
| K30 | Perimeter seal | – | 14 | EPDM |
| K32 | Hinge, frame part | – | 4 | 1.4301 |
| K33 | Hinge, door part | – | 4 | 1.4301 |
| K34 | Lever latch | DUMMY-1004 | 4 | PA6 GF30 |
| K37 | Compact filter 592 × 592 × 292 | DUMMY-1001 | 1 | Glass fibre, plastic |
| K40 | Filter clamp | – | 4 | 1.4301 |
| K41 | Sealing strip partition | – | 12 | EPDM |
| K42 | Heat exchanger | – | 1 | Cu/Al |
| K46 | Condensate drain | – | 1 | 1.4301 |
| K47 | Pipe penetration | – | 3 | PA6 |
| K49 | Inlet cone | – | 1 | DX51D+Z275 |
| K50 | Impeller 355 | – | 1 | Aluminium |
| K51 | Motor | DUMMY-1002 | 1 | Mixed |
| K54 | Vibration damper | DUMMY-1003 | 4 | NR/steel |
