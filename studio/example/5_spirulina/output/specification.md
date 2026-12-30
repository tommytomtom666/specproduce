# Spirulina system for the garden

Generated automatically from version 1. Please make changes to the design, not in this file.

A system that can be set up in the garden delivers, by calculation, 10 g of dried spirulina per day in the warm months and can be assembled from ordered parts with DIY tools.

## Requirements

| No. | Requirement | Type | Level | Target | Actual | Result |
|---|---|---|---|---|---|---|
| A01 | Assembly with frame, culture tank, driven circulation, hinged protective hood and harvest station for filtering | F | – | – | – | check yourself |
| A02 | Really buildable: made parts producible on the machine park, sheet metal parts without rule violations | F | – | <= 0 | 0 | met |
| A03 | Water surface (inner length x inner width of the tank) at least 2.5 m2 for 10 g/day at 4 g/m2 day | M | – | >= 2.5 | 2.513 | met |
| A04 | Culture depth at least 100 mm | F | – | >= 100 | 150 | met |
| A05 | Culture depth at most 200 mm | F | – | <= 200 | 150 | met |
| A06 | Freeboard between water level and tank rim at least 40 mm | M | – | >= 40 | 50 | met |
| A07 | Length of the closed system at most 2600 mm | M | – | <= 2600 | 2538 | met |
| A08 | Width of the closed system at most 1400 mm | M | – | <= 1400 | 1391 | met |
| A09 | Frame with tank full to the brim (6600 N on seven cross members, six foot faces fixed): safety against yielding at least 2 | F | – | >= 2 | 3.82 | met |
| A10 | Frame with tank full to the brim: deformation at most 4 mm | F | – | <= 4 | 1.214 | met |
| A11 | Paddle wheel makes at least one full revolution at 25 rpm with the hood closed | F | – | >= 360 | 471.5 | met |
| A12 | Paddle wheel runs without collision | F | – | <= 1 | 0 | met |
| A13 | Hood opens to 75 degrees, verification with 1 degree of calculation tolerance | F | – | >= 74 | 75.07 | met |
| A14 | Hood moves without collision | F | – | <= 1 | 0 | met |
| A15 | Bearing force of the hood hinges at most 600 N in total | M | – | <= 600 | 579.6 | met |
| A16 | Hand force on the hood at most 60 N | W | – | – | – | check yourself |
| A17 | Parts in contact with the medium food-safe and resistant to alkali, no aluminium and no zinc in the medium | F | – | – | – | check yourself |
| A18 | Electrics at the system with 12 V, power supply outside the splash zone, connection through RCD 30 mA | F | – | – | – | check yourself |
| A19 | Lockable hood against leaves, insects, rain and children falling in | F | – | – | – | check yourself |
| A20 | Hood switch stops the wheel drive when opened | F | – | – | – | check yourself |
| A21 | Tank rim at least 850 mm above ground | M | – | >= 850 | 904.5 | met |
| A22 | Tank rim at most 950 mm above ground | M | – | <= 950 | 904.5 | met |
| A23 | Heaviest single part (tank with welded baffle) at most 60 kg | M | – | <= 60 | 52.53 | met |
| A24 | Empty mass of the system at most 160 kg | W | – | <= 160 | 146.5 | met |
| A25 | Two-stage filtering: pre-screen 200 micrometres, then filter 30 to 50 micrometres | F | – | – | – | check yourself |
| A26 | Control culture temperature: target 35 to 37 degrees C, never above 38 degrees C, with thermostat-controlled fan, alarm and shading net | F | – | – | – | check yourself |
| A27 | Air inlet in the left gable large, without deducting the grille, at least 45000 mm2 | M | – | >= 4.5e+04 | 4.8e+04 | met |
| A28 | Ground clearance of the paddles at least 15 mm | M | – | >= 15 | 20 | met |
| A29 | Roof pitch of the hood at least 7 degrees | M | – | >= 7 | 7 | met |
| A30 | Tank can be emptied through a drain valve, a remainder for wiping out is allowed | M | – | – | – | check yourself |
| A31 | Parts do not interfere | F | – | <= 1 | 0 | met |
| A32 | Rotating parts outside the hood firmly covered, motor and control box in IP65 | F | – | – | – | check yourself |
| A33 | Frame with load on the harvest station (6000 N on seven cross members, 600 N on two harvest brackets, six foot faces fixed): safety against yielding at least 2 | F | – | >= 2 | 2.22 | met |
| A34 | Frame with load on the harvest station: deformation at most 5 mm | F | – | <= 5 | 1.673 | met |

## Parameter

| Name | Meaning | Value | from | to | Unit |
|---|---|---|---|---|---|
| `tank_length` | Inner length of the tank, frame length = value + 50, baffle length = value - 1030. Inner width 1030 and depth 200 are fixed | 2440 | 2430 | 2440 | mm |
| `culture_depth` | Water level in operation, not modelled as a body | 150 | 120 | 150 | mm |
| `prop_length` | Length of the legs, determines the rim height | 560 | 530 | 600 | mm |
| `profile_wall` | Wall thickness of the 50x50 square tubes | 3 | 3 | 5 | mm |
| `wheel_diameter` | Outer diameter of the paddle wheel, axis height above tank bottom = 20 + half the diameter, recess height of the hood = axis height - 170 | 400 | 400 | 410 | mm |
| `paddle_count` | Number of paddles and spider arms | 6 | 4 | 6 | pcs |
| `hood_height_front` | Height of the hood at the front edge | 270 | 270 | 300 | mm |
| `hood_slope` | Roof pitch towards the front | 7 | 7 | 10 | degrees |
| `hood_opening` | Opening angle at the stop | 75 | 70 | 75 | degrees |
| `harvest_length` | Outer length of the harvest tray, frame 40 mm shorter | 600 | 500 | 600 | mm |
| `harvest_depth` | Outer depth of the harvest tray, frame 40 mm narrower | 265 | 240 | 265 | mm |

## Assumptions

- Two people with 5 g of dry mass each per day, floor space 2.6 x 1.4 m and operation only in warm months come from the assumed framework in guidelines-spirulina.md, not from the user.
- Yield 4 g/m2 day is the upper source value without added CO2. 10 g/day hold under good conditions, cool or cloudy days deliver less.
- The machine park contains sample values (example: true). Producibility is only certain with real data.
- Density of the culture 1020 kg/m3, efficiency of the paddle wheel 0.2, flow 0.2 m/s.
- FEM case rack, load 6600 N: water full to the brim 5030, tank 520, hood 275, wheel and drive 110, harvest station with a person leaning on it 600, rounded. Vertical and even on the top faces of the seven cross members, six foot faces fixed.
- FEM case harvest: 6000 N evenly on the seven cross members and 600 N vertically on the top faces of the two harvest brackets, supports as in the case rack.
- Limits for safety, deformation, bearing force, hand force, mass, freeboard and rim height are engineering assumptions.
- Dimensions, masses and mean densities of the purchased parts are placeholders and must be matched when ordering.
- The multiwall sheet is treated as a solid body with a mean density of 170 kg/m3 (1.7 kg/m2 at 10 mm).
- Fan chosen with at least 150 m3/h. Calculated requirement about 76 m3/h in full sun, outdoor air 28 degrees C with 50 percent humidity and 70 percent saturation.
- MuJoCo case hood: rotation about the rear axis from 0 to 75 degrees with its own weight, two gas springs with 150 N extended and about 42 percent force increase over 300 mm stroke, length with joints extended 700 mm, stop at 75 degrees.
- MuJoCo case wheel: 25 rpm, at least one revolution, counter-torque 3.2 Nm, hood closed.
- The parts library is empty, so no component has an article number.

## Notes

- Food safety: only use starter culture Arthrospira platensis from a tested source and have the harvest tested for microcystins in a laboratory before eating any of it.
- Overheating is the greatest operating danger. In full sun the culture rises by about 2.9 K per hour without losses. The fan is only sized by calculation, A26 only counts as met after a trial run with water on a hot day. Remove the air inlet cover in warm weather and top up evaporation of up to about 1.8 litres per hour.
- Polycarbonate is not permanently resistant to aqueous alkalis. It lies outside the medium, rinse off splashes and treat the sheets as wear parts.
- Wind: do not open the hood above 6.5 m/s. With an empty tank the system must be anchored, otherwise it can tip at 25 m/s. Every anchor lug must hold 500 N, hinges and latches at least 500 N each.
- When open, the hood protrudes about 400 mm to the back. Keep 500 mm clear there. A pull strap on the handle is used for closing.
- The paddle wheel has a diameter of 400 instead of the 700 mm named in the knowledge base because it has to fit under the hood. The speed is adjustable from 10 to 30 rpm, operating point 25 rpm.
- The tank blank of about 2888 x 1478 mm almost fills the 3000 x 1500 mm sheet in width. Box tooling is needed for 200 mm deep walls.
- Pickle and passivate weld seams in the tank and on the wheel. This is done externally and is not in the machine park.
- Long tubes do not fit on the machining centre. Make holes by hand during assembly, the gusset plates serve as a template. Separate stainless steel and aluminium with intermediate layers.
- Shaft and multiwall sheets are bought cut to size because the machine park has no suitable machine for them.
- Roof sheets, front panels and rear panels are split at x = 0. The webs run along the slope or vertically.
- The front wall of the hood has a recess open at the bottom at x = -450 for bearing block and shaft, in angle and front panel. Width 70 mm, height up to 33 mm above the shaft axis, nominally 50 mm.
- Not modelled are water, screws, cables, hood switch, thermostat with alarm, pump timer, shading net, safety strap and pull strap. Apart from the water, they have to be procured for operation or safety.
- The throughput of the 40 micrometre cloth is not documented and must be determined in a test.

## Made parts

The machine park still contains sample values. Workstations and times are therefore only an illustration.

### K01 Side rail 50x50x3

- Quantity: 2
- Material: EN AW-6060 T66
- Dimensions: 50 × 50, length 2490
- Mass per piece: 3.792 kg
- Sawing: Double mitre saw (SAW-1)

### K02 Cross member 50x50x3

- Quantity: 7
- Material: EN AW-6060 T66
- Dimensions: 50 × 50, length 1090
- Mass per piece: 1.66 kg
- Sawing: Double mitre saw (SAW-1)

### K03 Leg 50x50x3

- Quantity: 6
- Material: EN AW-6060 T66
- Dimensions: 50 × 50, length 560
- Mass per piece: 0.8528 kg
- Sawing: Double mitre saw (SAW-1)

### K04 Gusset plate lengthwise

- Quantity: 6
- Material: 1.4404
- Dimensions: Plate 3 mm, blank 170 × 160
- Mass per piece: 0.4911 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)

### K05 Gusset plate crosswise

- Quantity: 4
- Material: 1.4404
- Dimensions: Plate 3 mm, blank 220 × 150
- Mass per piece: 0.5847 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)

### K06 Bracket cross member

- Quantity: 14
- Material: 1.4404
- Dimensions: Sheet 3 mm, blank 74.6 × 40, 1 bends
- Mass per piece: 0.07038 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 170 t, 3 m (BEND-2)

### K09 Culture tank

- Quantity: 1
- Material: 1.4404
- Dimensions: Bounding dimensions 2490 × 1080 × 201.5
- Mass per piece: 48.77 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 50 t, 1.25 m (BEND-1)
- Welding: Welding station MAG and TIG (WELD-1)
- Inspection: Inspection station (CHECK-1)

### K10 Baffle

- Quantity: 1
- Material: 1.4404
- Dimensions: Sheet 1.5 mm, blank 1410 × 222.3, 1 bends
- Mass per piece: 3.765 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 170 t, 3 m (BEND-2)
- Welding: Welding station MAG and TIG (WELD-1)

### K13 Wheel spider

- Quantity: 2
- Material: 1.4404
- Dimensions: Bounding dimensions 380 × 359.1 × 20
- Mass per piece: 0.8563 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Welding: Welding station MAG and TIG (WELD-1)

### K14 Paddle

- Quantity: 6
- Material: 1.4404
- Dimensions: Plate 1.5 mm, blank 460 × 130
- Mass per piece: 0.7118 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)

### K15 Bearing block tank rim

- Quantity: 1
- Material: PE-HD
- Dimensions: Bounding dimensions 60 × 50 × 34
- Mass per piece: 0.0862 kg
- Milling: 3-axis machining centre (BAZ-1)
- Drilling: 3-axis machining centre (BAZ-1)

### K16 Bearing block baffle

- Quantity: 1
- Material: PE-HD
- Dimensions: Bounding dimensions 75 × 60 × 36
- Mass per piece: 0.1415 kg
- Milling: 3-axis machining centre (BAZ-1)
- Drilling: 3-axis machining centre (BAZ-1)

### K19 Motor bracket

- Quantity: 1
- Material: 1.4404
- Dimensions: Bounding dimensions 361.5 × 120 × 64
- Mass per piece: 1.201 kg
- Production: process not yet defined

### K21 Hood gable left with air inlet

- Quantity: 1
- Material: 1.4404
- Dimensions: Bounding dimensions 1057 × 397 × 20
- Mass per piece: 4.264 kg
- Production: process not yet defined

### K22 Middle rib

- Quantity: 1
- Material: 1.4404
- Dimensions: Bounding dimensions 1057 × 397 × 40
- Mass per piece: 1.617 kg
- Production: process not yet defined

### K23 Hood angle front bottom 70x25

- Quantity: 1
- Material: 1.4404
- Dimensions: Bounding dimensions 2480 × 70 × 25
- Mass per piece: 2.692 kg
- Production: process not yet defined

### K24 Hood angle rear bottom 25x25

- Quantity: 1
- Material: 1.4404
- Dimensions: Sheet 1.5 mm, blank 2480 × 47.3, 1 bends
- Mass per piece: 1.414 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 170 t, 3 m (BEND-2)

### K25 Hood angle front top 25x25

- Quantity: 1
- Material: 1.4404
- Dimensions: Sheet 1.5 mm, blank 2480 × 47.3, 1 bends
- Mass per piece: 1.414 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 170 t, 3 m (BEND-2)

### K26 Hood angle rear top 25x25

- Quantity: 1
- Material: 1.4404
- Dimensions: Sheet 1.5 mm, blank 2480 × 47.3, 1 bends
- Mass per piece: 1.414 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 170 t, 3 m (BEND-2)

### K32 Ventilation cover

- Quantity: 1
- Material: 1.4404
- Dimensions: Plate 1.5 mm, blank 440 × 160
- Mass per piece: 0.8442 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)

### K33 Hinge bracket U-shape

- Quantity: 3
- Material: 1.4404
- Dimensions: Sheet 2 mm, blank 322 × 74.8, 2 bends
- Mass per piece: 0.3864 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 50 t, 1.25 m (BEND-1)

### K38 Harvest tray

- Quantity: 1
- Material: 1.4404
- Dimensions: Sheet 1.5 mm, blank 814.6 × 479.6, 4 bends
- Mass per piece: 4.102 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 50 t, 1.25 m (BEND-1)
- Welding: Welding station MAG and TIG (WELD-1)

### K39 Harvest bracket

- Quantity: 2
- Material: 1.4404
- Dimensions: Sheet 5 mm, blank 381 × 301, 2 bends
- Mass per piece: 3.075 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 170 t, 3 m (BEND-2)

### K40 Sieve frame

- Quantity: 2
- Material: 1.4404
- Dimensions: Sheet 1.5 mm, blank 634.6 × 299.6, 4 bends
- Mass per piece: 1.218 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 50 t, 1.25 m (BEND-1)

### K43 Support strip 15 mm

- Quantity: 2
- Material: PE-HD
- Dimensions: Plate 15 mm, blank 215 × 20
- Mass per piece: 0.0613 kg
- Milling: 3-axis machining centre (BAZ-1)

### K47 Hood gable right with fan opening

- Quantity: 1
- Material: 1.4404
- Dimensions: Bounding dimensions 1057 × 397 × 20
- Mass per piece: 4.696 kg
- Production: process not yet defined

### K50 Coupling cover

- Quantity: 1
- Material: 1.4404
- Dimensions: Sheet 1.5 mm, blank 347.6 × 75.3, 3 bends
- Mass per piece: 0.2475 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 50 t, 1.25 m (BEND-1)

### K51 Anchor lug

- Quantity: 4
- Material: 1.4404
- Dimensions: Sheet 3 mm, blank 164.6 × 80, 1 bends
- Mass per piece: 0.3129 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Bending: Press brake 170 t, 3 m (BEND-2)

## Purchased parts

| Part | Description | Article number | Qty | Material |
|---|---|---|---|---|
| K07 | Adjustable foot | – | 6 | Stainless steel 1.4301 |
| K08 | Support strip 3 mm | – | 7 | EPDM |
| K11 | Drain valve | – | 1 | Stainless steel 1.4408 |
| K12 | Wheel shaft 20 h9 | – | 1 | 1.4404 |
| K17 | Shaft coupling | – | 1 | Stainless steel 1.4305 |
| K18 | Gear motor 12 V 8 Nm IP65 | – | 1 | Steel and copper, averaged |
| K20 | Control box 12 V IP65 | – | 1 | Plastic housing, averaged |
| K27 | Roof sheet multiwall 10 mm | – | 2 | Polycarbonate multiwall sheet |
| K28 | Front panel multiwall 10 mm | – | 2 | Polycarbonate multiwall sheet |
| K29 | Rear panel multiwall 10 mm | – | 2 | Polycarbonate multiwall sheet |
| K30 | Hood seal 3 mm | – | 1 | EPDM |
| K31 | Insect screen air inlet | – | 1 | Stainless steel 1.4401 mesh |
| K34 | Hinge | – | 3 | Stainless steel 1.4301 |
| K35 | Gas spring stroke 300 mm 150 N | – | 2 | Stainless steel V4A, averaged |
| K36 | Hood handle | – | 1 | Stainless steel 1.4301 |
| K37 | Toggle latch lockable | – | 2 | Stainless steel 1.4301 |
| K41 | Filter cloth 40 micrometres | – | 1 | PA6.6 cloth |
| K42 | Pre-screen 200 micrometres | – | 1 | PA6.6 cloth |
| K44 | Submersible pump 12 V | – | 1 | Plastic housing, averaged |
| K45 | Delivery line | – | 1 | Silicone hose food-safe |
| K46 | Return line 1/2 inch | – | 1 | PP pipe food-safe |
| K48 | Fan 12 V 120x120x25 | – | 1 | Plastic housing, averaged |
| K49 | Insect screen fan | – | 1 | Stainless steel 1.4401 mesh |
