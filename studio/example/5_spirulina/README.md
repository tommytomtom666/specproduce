# Spirulina unit

**Designed by the agents, moved in simulation**

![Spirulina unit with open hood, paddle wheel and harvest tray](../../../docs/images/samples/spirulina.jpg)

The agents of the app developed this unit themselves, from three sentences and a page of expert values. They compared three concepts, had them rated by an independent reviewer, calculated yield, drive and frame, and wrote the code.

> The run was in German, the texts were translated afterwards. Motor and pump are placeholders.

[Turn the model in 3D on the website](https://tommytomtom666.github.io/specproduce/examples/spirulina/) · [All examples](../README.md)

## Task

> A spirulina factory for home, for the garden, that can really be built. As a complete assembly with frame, culture tank, driven circulation, hinged protective hood and harvest station for filtering. The framework and the technical values are in the knowledge base (guidelines-spirulina.md). Calculate it all: yield, water mass, drive, load capacity of the frame with FEM at a full tank, and the motion of circulation or hood with MuJoCo.

| Size | Mass | Pieces | Requirements met |
|---|---|---|---|
| 2538 × 1391 × 1319 mm | 146.5 kg | 116 | 24 of 34 |

## What the agent run took

This is the only example from a real run of the agents. A reviewer with a fresh view rated the concepts and checked the calculations. After approval of the analysis, code, measurement and simulation followed.

| Quantity | Value |
|---|---|
| Language model | Claude Opus 5.6 |
| Duration | 59 minutes |
| API cost | 11.21 US dollars |
| Tokens read | 5.6 million |
| Tokens written | 275,000 |

[Log of the run](agent_run.json)

[Analysis with the three concepts](analysis.md)

## Requirements and results

SpecProduce checks everything that can be measured or calculated, and does so again for each new version.

| No. | Requirement | Kind | Target | Actual | Check | Result |
|---|---|---|---|---|---|---|
| A01 | Assembly with frame, culture tank, driven circulation, hinged protective hood and harvest station for filtering | Fixed | – | – | Checked by eye | verify by hand |
| A02 | Really buildable: made parts producible on the machine park, sheet metal parts without rule violations | Fixed | ≤ 0 | 0 | Measured on the model | met |
| A03 | Water surface (inner length x inner width of the tank) at least 2.5 m2 for 10 g/day at 4 g/m2 day | Minimum | ≥ 2.5 m² | 2.51 m² | Measured on the model | met |
| A04 | Culture depth at least 100 mm | Fixed | ≥ 100 mm | 150 mm | Measured on the model | met |
| A05 | Culture depth at most 200 mm | Fixed | ≤ 200 mm | 150 mm | Measured on the model | met |
| A06 | Freeboard between water level and tank rim at least 40 mm | Minimum | ≥ 40 mm | 50 mm | Measured on the model | met |
| A07 | Length of the closed system at most 2600 mm | Minimum | ≤ 2,600 mm | 2,538 mm | Measured on the model | met |
| A08 | Width of the closed system at most 1400 mm | Minimum | ≤ 1,400 mm | 1,391 mm | Measured on the model | met |
| A09 | Frame with tank full to the brim (6600 N on seven cross members, six foot faces fixed): safety against yielding at least 2 | Fixed | ≥ 2 | 3.82 | FEM | met |
| A10 | Frame with tank full to the brim: deformation at most 4 mm | Fixed | ≤ 4 mm | 1.21 mm | FEM | met |
| A11 | Paddle wheel makes at least one full revolution at 25 rpm with the hood closed | Fixed | ≥ 360 ° | 471.5 ° | Motion simulation | met |
| A12 | Paddle wheel runs without collision | Fixed | ≤ 1 mm³ | 0 mm³ | Motion simulation | met |
| A13 | Hood opens to 75 degrees, verification with 1 degree of calculation tolerance | Fixed | ≥ 74 ° | 75.1 ° | Motion simulation | met |
| A14 | Hood moves without collision | Fixed | ≤ 1 mm³ | 0 mm³ | Motion simulation | met |
| A15 | Bearing force of the hood hinges at most 600 N in total | Minimum | ≤ 600 N | 579.6 N | Motion simulation | met |
| A16 | Hand force on the hood at most 60 N | Wish | – | – | Checked by eye | verify by hand |
| A17 | Parts in contact with the medium food-safe and resistant to alkali, no aluminium and no zinc in the medium | Fixed | – | – | Checked by eye | verify by hand |
| A18 | Electrics at the system with 12 V, power supply outside the splash zone, connection through RCD 30 mA | Fixed | – | – | Checked by eye | verify by hand |
| A19 | Lockable hood against leaves, insects, rain and children falling in | Fixed | – | – | Checked by eye | verify by hand |
| A20 | Hood switch stops the wheel drive when opened | Fixed | – | – | Checked by eye | verify by hand |
| A21 | Tank rim at least 850 mm above ground | Minimum | ≥ 850 mm | 904.5 mm | Measured on the model | met |
| A22 | Tank rim at most 950 mm above ground | Minimum | ≤ 950 mm | 904.5 mm | Measured on the model | met |
| A23 | Heaviest single part (tank with welded baffle) at most 60 kg | Minimum | ≤ 60 kg | 52.5 kg | Measured on the model | met |
| A24 | Empty mass of the system at most 160 kg | Wish | ≤ 160 kg | 146.5 kg | Measured on the model | met |
| A25 | Two-stage filtering: pre-screen 200 micrometres, then filter 30 to 50 micrometres | Fixed | – | – | Checked by eye | verify by hand |
| A26 | Control culture temperature: target 35 to 37 degrees C, never above 38 degrees C, with thermostat-controlled fan, alarm and shading net | Fixed | – | – | Checked by eye | verify by hand |
| A27 | Air inlet in the left gable large, without deducting the grille, at least 45000 mm2 | Minimum | ≥ 45,000 mm² | 48,000 mm² | Measured on the model | met |
| A28 | Ground clearance of the paddles at least 15 mm | Minimum | ≥ 15 mm | 20 mm | Measured on the model | met |
| A29 | Roof pitch of the hood at least 7 degrees | Minimum | ≥ 7 ° | 7 ° | Measured on the model | met |
| A30 | Tank can be emptied through a drain valve, a remainder for wiping out is allowed | Minimum | – | – | Checked by eye | verify by hand |
| A31 | Parts do not interfere | Fixed | ≤ 1 mm³ | 0 mm³ | Measured on the model | met |
| A32 | Rotating parts outside the hood firmly covered, motor and control box in IP65 | Fixed | – | – | Checked by eye | verify by hand |
| A33 | Frame with load on the harvest station (6000 N on seven cross members, 600 N on two harvest brackets, six foot faces fixed): safety against yielding at least 2 | Fixed | ≥ 2 | 2.22 | FEM | met |
| A34 | Frame with load on the harvest station: deformation at most 5 mm | Fixed | ≤ 5 mm | 1.67 mm | FEM | met |

The code was also built with 18 other sets of dimensions. 18 of them gave a valid model.

## Drawings

**Drawing sheet of the assembly** [PDF](output/drawing.pdf)

![Drawing sheet of the assembly](output/drawing.png)

**Section with dimensions** [PDF](output/drawing_section.pdf)

![Section with dimensions](output/drawing_section.png)

## Simulation

**Frame with tank full to the brim, 6600 N**: highest stress 52.4 MPa, deformation 1.21 mm, safety 3.82.

Parts firmly connected, corner radii of the tubes and brackets neglected. Six foot faces fixed.

![Frame with tank full to the brim, 6600 N](output/fem_rack.png)

**Frame with load on the harvest station, 6000 N and 600 N**: highest stress 90.2 MPa, deformation 1.67 mm, safety 2.22.

Parts firmly connected, corner radii of the tubes and brackets neglected. Six foot faces fixed. The harvest brackets are bonded to the side rail over the full face. The two M6 screws per bracket and the lifting of the flange between them are not represented, the real stress there is higher.

![Frame with load on the harvest station, 6000 N and 600 N](output/fem_harvest.png)

**Motion in MuJoCo**

- Paddle wheel at 25 rpm with the hood closed. Water resistance as constant friction torque 3.2 Nm, motor with linear characteristic (8 Nm standstill).
- Hood opens with hand force and gas springs. Two gas springs 150 N, 42 % increase over 300 mm stroke, their moment linear between closed and open. Hand force 45 N at the handle to 18 s. Slowly guided opening: damping 600 Nms/wheel stands for damped gas springs and a hand that brakes at the pull strap (assumption). If the hood drops into the stop unbraked, the bearing force is much higher. Toggle latches released, gas springs shown in the closed position.

## Bill of materials

<details><summary>Show all items</summary>

| Item | Qty | Name | Material | Mass in kg |
|---|---|---|---|---|
| 1 | 2 | Side rail 50x50x3 | EN AW-6060 T66 | 7.58 |
| 2 | 7 | Cross member 50x50x3 | EN AW-6060 T66 | 11.6 |
| 3 | 6 | Leg 50x50x3 | EN AW-6060 T66 | 5.12 |
| 4 | 6 | Gusset plate lengthwise | 1.4404 | 2.95 |
| 5 | 4 | Gusset plate crosswise | 1.4404 | 2.34 |
| 6 | 14 | Bracket cross member | 1.4404 | 0.985 |
| 7 | 6 | Adjustable foot | Stainless steel 1.4301 | 3.4 |
| 8 | 7 | Support strip 3 mm | EPDM | 1.29 |
| 9 | 1 | Culture tank | 1.4404 | 48.8 |
| 10 | 1 | Baffle | 1.4404 | 3.76 |
| 11 | 1 | Drain valve | Stainless steel 1.4408 | 0.782 |
| 12 | 1 | Wheel shaft 20 h9 | 1.4404 | 1.48 |
| 13 | 2 | Wheel spider | 1.4404 | 1.71 |
| 14 | 6 | Paddle | 1.4404 | 4.27 |
| 15 | 1 | Bearing block tank rim | PE-HD | 0.0862 |
| 16 | 1 | Bearing block baffle | PE-HD | 0.141 |
| 17 | 1 | Shaft coupling | Stainless steel 1.4305 | 0.217 |
| 18 | 1 | Gear motor 12 V 8 Nm IP65 | Steel and copper, averaged | 2 |
| 19 | 1 | Motor bracket | 1.4404 | 1.2 |
| 20 | 1 | Control box 12 V IP65 | Plastic housing, averaged | 0.741 |
| 21 | 1 | Hood gable left with air inlet | 1.4404 | 4.26 |
| 22 | 1 | Middle rib | 1.4404 | 1.62 |
| 23 | 1 | Hood angle front bottom 70x25 | 1.4404 | 2.69 |
| 24 | 1 | Hood angle rear bottom 25x25 | 1.4404 | 1.41 |
| 25 | 1 | Hood angle front top 25x25 | 1.4404 | 1.41 |
| 26 | 1 | Hood angle rear top 25x25 | 1.4404 | 1.41 |
| 27 | 2 | Roof sheet multiwall 10 mm | Polycarbonate multiwall sheet | 4.62 |
| 28 | 2 | Front panel multiwall 10 mm | Polycarbonate multiwall sheet | 1.13 |
| 29 | 2 | Rear panel multiwall 10 mm | Polycarbonate multiwall sheet | 1.69 |
| 30 | 1 | Hood seal 3 mm | EPDM | 0.553 |
| 31 | 1 | Insect screen air inlet | Stainless steel 1.4401 mesh | 0.176 |
| 32 | 1 | Ventilation cover | 1.4404 | 0.844 |
| 33 | 3 | Hinge bracket U-shape | 1.4404 | 1.16 |
| 34 | 3 | Hinge | Stainless steel 1.4301 | 0.26 |
| 35 | 2 | Gas spring stroke 300 mm 150 N | Stainless steel V4A, averaged | 1.17 |
| 36 | 1 | Hood handle | Stainless steel 1.4301 | 0.134 |
| 37 | 2 | Toggle latch lockable | Stainless steel 1.4301 | 1.75 |
| 38 | 1 | Harvest tray | 1.4404 | 4.1 |
| 39 | 2 | Harvest bracket | 1.4404 | 6.15 |
| 40 | 2 | Sieve frame | 1.4404 | 2.44 |
| 41 | 1 | Filter cloth 40 micrometres | PA6.6 cloth | 0.0199 |
| 42 | 1 | Pre-screen 200 micrometres | PA6.6 cloth | 0.0199 |
| 43 | 2 | Support strip 15 mm | PE-HD | 0.123 |
| 44 | 1 | Submersible pump 12 V | Plastic housing, averaged | 0.49 |
| 45 | 1 | Delivery line | Silicone hose food-safe | 0.0712 |
| 46 | 1 | Return line 1/2 inch | PP pipe food-safe | 0.0475 |
| 47 | 1 | Hood gable right with fan opening | 1.4404 | 4.7 |
| 48 | 1 | Fan 12 V 120x120x25 | Plastic housing, averaged | 0.0817 |
| 49 | 1 | Insect screen fan | Stainless steel 1.4401 mesh | 0.0507 |
| 50 | 1 | Coupling cover | 1.4404 | 0.247 |
| 51 | 4 | Anchor lug | 1.4404 | 1.25 |

</details>

## Parameters

These dimensions can be changed in the configurator without a language model.

| Parameter | Value | From | To |
|---|---|---|---|
| Inner length of the tank, frame length = value + 50, baffle length = value - 1030. Inner width 1030 and depth 200 are fixed | 2,440 | 2,430 | 2,440 |
| Water level in operation, not modelled as a body | 150 | 120 | 150 |
| Length of the legs, determines the rim height | 560 | 530 | 600 |
| Wall thickness of the 50x50 square tubes | 3 | 3 | 5 |
| Outer diameter of the paddle wheel, axis height above tank bottom = 20 + half the diameter, recess height of the hood = axis height - 170 | 400 | 400 | 410 |
| Number of paddles and spider arms | 6 pcs | 4 | 6 |
| Height of the hood at the front edge | 270 | 270 | 300 |
| Roof pitch towards the front | 7 degrees | 7 | 10 |
| Opening angle at the stop | 75 degrees | 70 | 75 |
| Outer length of the harvest tray, frame 40 mm shorter | 600 | 500 | 600 |
| Outer depth of the harvest tray, frame 40 mm narrower | 265 | 240 | 265 |

## Assumptions and limits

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

## Files

| File | Content |
|---|---|
| [output/model.step.zip](output/model.step.zip) | 3D model for any CAD program |
| [output/drawing.pdf](output/drawing.pdf) | Drawing |
| [output/bom.csv](output/bom.csv) | Bill of materials |
| [output/specification.md](output/specification.md) | Specification sheet with all results |
| [model.py](model.py) | Parametric code of the model |
| [spec.json](spec.json) | Specification |
| [analysis.md](analysis.md) | Analysis: functions, variants, calculations |
| [agent_run.json](agent_run.json) | Log of the agent run |
| [knowledge](knowledge) | Expert knowledge for the agents |

STL, part files and the other sheets are created by the app when it builds the example.
