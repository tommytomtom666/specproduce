# Temperature sensor for baby socks

**From one sentence to housing, circuit and phone page, by a real agent run**

![Flat sensor pod next to its fabric pocket on the left, taken apart with battery, circuit board and temperature sensors on the right](../../../docs/images/samples/baby_sock_sensor.jpg)

A small pod in a sewn pocket on the ankle of a sock measures the temperature of the foot through the fabric. A Raspberry Pi in the room receives the readings and shows them on a phone. If the foot stays cool, the page asks you to feel the baby's chest or neck.

> This is a design that has not been built. It is not a medical device and not a baby monitor, and it does not replace supervision. Cool feet alone do not mean that a baby is too cold. Do not put a homemade device with a battery on a child before it has been tested by experts.

[Turn the model in 3D on the website](https://tommytomtom666.github.io/specproduce/examples/baby-sock-sensor/) · [All examples](../README.md)

## Task

> A sensor to be worn on a child's foot. It measures the temperature and tells a phone whether the baby is too cold. It could be integrated into socks.
>
> Framework, values with sources and safety are in the knowledge base (guidelines-baby-sock-sensor.md). Keep the design small and easy to build: at most three subassemblies and about ten different parts. Check virtually what can be checked virtually: size and mass, small parts test, skin temperature in normal operation with FEM, battery runtime, current paths and the messages of the software on a simulated device.

| Size | Mass | Pieces | Requirements met |
|---|---|---|---|
| 54 × 46 × 15 mm | 0.013 kg | 15 | 37 of 46 |

## Assembly manual

Twelve steps with pictures, from the single parts to the closed pod in its pocket, with the values to measure on the way. It also names the parts that have to be made first. Nobody has tried the steps on real parts yet.

[Assembly manual in English (PDF, 8 pages)](assembly/assembly_manual.pdf)

[Assembly manual in German (PDF, 8 pages)](assembly/montageanleitung.pdf)

## The run, step by step

This is the record of a paid run on 31 December 2026. Kimi K3.1 Pro wrote specification and circuit, Claude Opus 5.6 wrote program and 3D model. It took 2 hours 21 minutes and cost 23.08 dollars. Most pictures show the German interface.

**Describe the wish**

Two sentences and a file with expert values are enough: what foot temperature can say, which parts are suitable, and what matters for the safety of a baby.

![Form with the wish and the uploaded knowledge file](../../../docs/images/baby_sock/1_wish.jpg)

**Analysis and specification**

The first agent compares three concepts and chooses a pod that is taken out of the sock. It writes 43 requirements, each with the way it is checked. Six of them can only be checked on the real part.

![Analysis with requirements in the app](../../../docs/images/baby_sock/2_analysis.jpg)

**Circuit**

The electronics agent connects battery, protection, controller and two temperature sensors. The app checks current paths, voltages and runtime.

![Circuit diagram of the sensor in the app](../../../docs/images/baby_sock/3_circuit.jpg)

**Program and phone page**

The software agent writes the program for the sensor, the Raspberry Pi and the phone page. 90 tests run on a simulated device. In this picture the simulated foot has been cool for more than 15 minutes.

![Phone page with the temperature curve and the notice to check the foot](../../../docs/images/baby_sock/4_phone.jpg)

**3D model and reviewers**

The code agent builds housing, sensors and pocket step by step and measures after every step. Then three reviewers without prior knowledge look for mistakes. After their first round the pod got a slanted corner, so that it only fits into the pocket the right way round.

![3D model of the sensor beside the checked requirements](../../../docs/images/baby_sock/5_model.jpg)

**Edited by AI**

In the tab for building blocks a sentence is enough: an engraved heart on the lid, so that two sensors can be told apart. A second sentence turned it into a choice of heart, star or moon. Both together cost 0.84 dollars, including one attempt that failed because of a mistake in the app.

![Building block written by the AI beside the 3D model](../../../docs/images/baby_sock/6_ai_edit.jpg)

**Change it in the configurator**

The new option is now a field in the configurator. From here on nobody needs a language model.

![The marking on the lid is switched on and changed in the configurator](../../../docs/images/baby_sock/configurator.gif)

## Film of the run

[![Film of the run in the app](../../../docs/images/baby_sock/poster.jpg)](https://tommytomtom666.github.io/specproduce/examples/baby-sock-sensor/#film)

Two and a half minutes, without sound, captions in German. The waiting times are shown as a time lapse of the real log.

## What has been checked and what has not

| Area | Checked | Still open |
|---|---|---|
| Housing | Dimensions, collisions, mass, screws and skin temperature by calculation | Printing, sealing, pressure on the ankle, small parts on the real device |
| Circuit | Connections, voltages, currents and runtime by rules, on paper | Data sheets of the purchased parts, battery faults, real runtime |
| Program | Automatic tests with a simulated device | Run on real hardware, radio range, calibration of the sensors |
| Safety | No test against standards | Child safety, battery, skin contact, false alarms and missed notices |

## What the reviewers still object to

In the first round three reviewing agents found 17 important defects. The others corrected them, for example a USB port that no cable would have reached and screw holes without grip. After the second round nothing critical was left, but 13 important points, partly the same from several reviewers. They would have to be settled before anyone builds the sensor:

| Place | Open point |
|---|---|
| Battery module | The circuit asks for an electronic current cut-off and a 45 °C cut-off with a thermal link to the controller. The model does not show them yet. The limit of the current cut-off is also set too loosely. |
| Sensors | Parts list and circuit still name two purchased modules and pads of 0.3 mm. The model needs one custom flexible board and pads of 1.0 mm. |
| Windows and seal | The milled bevel of the windows is missing from the manufacturing plan, and the adhesive is not listed. Nothing locks the USB plug in place. |
| Program | With a delay below 9 minutes a removed sensor can cause a false notice. The web server can be overloaded from the home network. |

## Requirements and results

SpecProduce checks everything that can be measured or calculated, and does so again for each new version.

| No. | Requirement | Kind | Target | Actual | Check | Result |
|---|---|---|---|---|---|---|
| A-01 | Measure foot temperature through one sock-fabric layer and transmit a timestamped reading by Bluetooth Low Energy advertising | Fixed | – | – | Software tests | met |
| A-02 | Show the reading and a persistent-cool-foot notice on an iPhone without relying on Web Bluetooth in Safari | Fixed | – | – | Software tests | met |
| A-03 | Retain the pod in a sewn pocket on the outside of the ankle with an overlapping flap and one fabric layer at the temperature window | Fixed | – | – | Checked by eye | check by eye |
| A-04 | Closed pod length is 42 mm | Wish | = 42 mm | 42 mm | Measured on the model | met |
| A-05 | Closed pod width is 36 mm | Wish | = 36 mm | 36 mm | Measured on the model | met |
| A-06 | Closed pod height is 12 mm | Wish | = 12 mm | 12 mm | Measured on the model | met |
| A-07 | Modelled wearable mass including the simplified pocket is at most 15 g | Minimum | ≤ 0.015 kg | 0.013 kg | Measured on the model | met |
| A-08 | Use no more than ten different component types | Minimum | ≤ 10 | 10 | Measured on the model | met |
| A-09 | Use no more than three subassemblies | Minimum | ≤ 3 | 3 | Measured on the model | met |
| A-10 | No unintended solid interference in the seated assembly | Minimum | ≤ 1 mm³ | 0 mm³ | Measured on the model | met |
| A-11 | The closed pod must not fit into the 31.7 mm diameter small-parts cylinder | Minimum | = 0 | 0 | Measured on the model | met |
| A-12 | Battery, screws, lid and sensor window are not accessible or detachable without a tool; the USB seal is captive | Minimum | – | – | Trial on the real part | trial needed |
| A-13 | Lid screws carry an assumed 20 N handling separation load with stress below 80 MPa | Minimum | ≤ 80 MPa | 4.35 MPa | Calculated | met |
| A-14 | Printed housing walls are at least 1.2 mm thick; the separate sealed metal thermal windows are dimensioned independently | Minimum | ≥ 1.2 mm | 1.2 mm | Measured on the model | met |
| A-15 | Printed lid-to-base locating clearance is at least 0.2 mm per side | Minimum | ≥ 0.2 mm | 0.2 mm | Measured on the model | met |
| A-16 | Accessible outside edges have a radius of at least 2 mm | Minimum | ≥ 2 mm | 2 mm | Measured on the model | met |
| A-17 | In normal operation the hottest skin-side surface remains at or below 38 °C with 36 °C skin and 25 °C room | Minimum | ≤ 38 °C | 36 °C | FEM | met |
| A-18 | The 100 mAh protected pack provides at least 48 h calculated runtime in normal operation | Minimum | ≥ 48 h | 146.6 h | Checked in the circuit | met |
| A-19 | The 3.3 V rail retains at least 20 % current reserve at simultaneous peak load | Minimum | ≥ 20 % | 52 % | Checked in the circuit | met |
| A-20 | Current reaches the electronics through both independent battery-line protections; USB reaches the battery only in charge state and through the charger | Minimum | – | – | Checked in the circuit | met |
| A-21 | A USB cable cannot be inserted while the pod is seated in the pocket; charging requires removal from the sock | Minimum | ≤ 0 mm | -3.45 mm | Measured on the model | met |
| A-22 | In charge state the pod does not measure or issue comfort readings and explicitly reports charging/not measuring | Minimum | – | – | Software tests | met |
| A-23 | Default 50 mA charging does not exceed 0.5 C for the 100 mAh pack | Minimum | ≤ 0.5 | 0.5 | Calculated | met |
| A-24 | In powered fault trials the independent pack/PPTC/thermal protection interrupts current within 10 s, the accessible surface stays at or below 48 °C, and no smoke or fire occurs | Minimum | – | – | Trial on the real part | trial needed |
| A-25 | After a valid on-foot reading below 28 °C for 15 min, ask the adult to feel the chest or back of the neck; never state as fact that the baby is too cold | Minimum | – | – | Software tests | met |
| A-26 | After a valid on-foot reading above 36.5 °C for 15 min, issue an overheating-check note | Minimum | – | – | Software tests | met |
| A-27 | Warm-up, off-foot and lost/invalid contact states have their own messages and never produce a cold-baby or all-clear message | Minimum | – | – | Software tests | met |
| A-28 | No reading for 3 min produces no connection, never all fine | Minimum | – | – | Software tests | met |
| A-29 | Sensor communication or plausibility failure produces sensor fault and inhibits comfort decisions | Minimum | – | – | Software tests | met |
| A-30 | Phone page shows trend and the comfort-only limitations: adult nearby, not a medical device or baby monitor, no SIDS prevention, check chest or neck | Minimum | – | – | Software tests | met |
| A-31 | Optional ntfy push is off by default, uses only the entered topic without a child's name, and network loss cannot create a false all-clear | Minimum | – | – | Software tests | met |
| A-32 | Closed pod resists saliva, sweat and wipe cleaning without moisture reaching the battery or electronics | Minimum | – | – | Trial on the real part | trial needed |
| A-33 | The perimeter gasket and captive USB plug have 0.15 to 0.25 mm designed compression at their sealing faces | Minimum | ≥ 0.15 mm | 0.2 mm | Measured on the model | met |
| A-34 | The sock is washable only after the complete pod has been removed | Minimum | – | – | Checked by eye | check by eye |
| A-35 | No cord, cable loop, magnet or skin adhesive is present on the baby | Minimum | – | – | Checked by eye | check by eye |
| A-36 | The pocket provides at least 2 mm total geometric ease in length and width around the pod | Minimum | ≥ 2 mm | 2 mm | Measured on the model | met |
| A-37 | Pocket, seams and rigid pod do not constrict the ankle or create a pressure point | Minimum | – | – | Trial on the real part | trial needed |
| A-38 | After inner/outer ambient compensation, assembled foot-temperature indication is within ±0.3 °C of a reference between 25 and 37 °C over the intended room, fabric and contact range | Minimum | – | – | Trial on the real part | trial needed |
| A-39 | Each printed housing part fits within the assumed 220 x 220 x 250 mm printer envelope | Minimum | = 1 | 1 | Measured on the model | met |
| A-40 | No accessible product rail exceeds 5 V DC | Minimum | ≤ 5 | 5 | Checked in the circuit | met |
| A-41 | Bounding parameter configurations remain within mass and interference limits | Minimum | 2 scenarios | 2 met | Scenarios | met |
| A-42 | Worn USB charging exclusion survives textile fit, tolerance and manipulation | Minimum | – | – | Trial on the real part | trial needed |
| A-43 | At least two closed-pod outer dimensions exceed 32 mm | Minimum | ≥ 2 | 2 | Measured on the model | met |
| BB-heart_mark | Motif on the lid can be switched on and off and fits at all its dimensions | Fixed | 3 scenarios | 3 met | Scenarios | met |
| ERC | Circuit without defects: connections, voltages, currents, wires | Fixed | – | – | Checked in the circuit | met |
| SW | All software tests pass with the simulated device | Fixed | – | – | Software tests | met |

In addition, 18 main dimensions and quantities between the subassemblies are checked. All results are in [measurement.json](output/measurement.json).

The code was also built with 24 other sets of dimensions. 24 of them gave a valid model.

## Drawings

**Drawing sheet of the assembly** [PDF](output/drawing.pdf)

![Drawing sheet of the assembly](output/drawing.png)

**Opened assembly without the outer parts** [PDF](output/drawing_inner.pdf)

![Opened assembly without the outer parts](output/drawing_inner.png)

**Circuit diagram** [PDF](output/schematic.pdf)

![Circuit diagram](output/schematic.png)

**Part sheet: Housing base with window seat** [PDF](output/drawing_K01.pdf)

![Part sheet: Housing base with window seat](output/drawing_K01.png)

## Simulation

**Skin-side temperature in normal operation, 0.5 mm sock layer, mesh 0.9 mm**: warmest spot on the skin side 36 °C.

3 mW in total, full contact over the whole pod floor, key corner, cover knit, posts, tails and gasket left out, normal operation only, no fault

![Skin-side temperature in normal operation, 0.5 mm sock layer, mesh 0.9 mm](output/fem_skin.png)

**Skin-side temperature in normal operation, 1.2 mm sock layer, mesh 0.9 mm**: warmest spot on the skin side 36 °C.

3 mW in total, full contact over the whole pod floor, key corner, cover knit, posts, tails and gasket left out, normal operation only, no fault

![Skin-side temperature in normal operation, 1.2 mm sock layer, mesh 0.9 mm](output/fem_skin_thick.png)

**Skin-side temperature in normal operation, 0.5 mm sock layer, mesh 1.8 mm**: warmest spot on the skin side 36 °C.

3 mW in total, full contact over the whole pod floor, key corner, cover knit, posts, tails and gasket left out, normal operation only, no fault

![Skin-side temperature in normal operation, 0.5 mm sock layer, mesh 1.8 mm](output/fem_skin_coarse.png)

**Skin-side temperature in normal operation, 1.2 mm sock layer, mesh 1.8 mm**: warmest spot on the skin side 36 °C.

3 mW in total, full contact over the whole pod floor, key corner, cover knit, posts, tails and gasket left out, normal operation only, no fault

![Skin-side temperature in normal operation, 1.2 mm sock layer, mesh 1.8 mm](output/fem_skin_thick_coarse.png)

## Bill of materials

| Item | Qty | Name | Material | Mass in kg |
|---|---|---|---|---|
| 1 | 1 | Housing base with window seat | PA12 | 0.0042 |
| 2 | 1 | Screwed housing lid | PA12 | 0.0031 |
| 3 | 1 | Captive gasket and USB plug | Silicone | 0.0003 |
| 4 | 1 | BLE controller with 50 mA charger | FR4 electronic assembly | 0.0011 |
| 5 | 1 | TMP117 flex sensor module | Flex electronic assembly with integral tail | 0.0004 |
| 6 | 1 | Protected 100 mAh power module | LiPo pack, PCM, PPTC, thermal cut-off and leads | 0.0019 |
| 7 | 2 | Anodised aluminium thermal window | EN AW-6061, anodised | 0.0002 |
| 8 | 2 | Electrically insulating thermal pad | Silicone thermal interface sheet | 0.0001 |
| 9 | 4 | M1.4 x 6 lid screw | Stainless steel 1.4301 | 0.0003 |
| 10 | 1 | Sewn sock pocket and flap | Cotton/elastane knit | 0.0013 |

## Parameters

These dimensions can be changed in the configurator without a language model.

| Parameter | Value | From | To |
|---|---|---|---|
| Frozen closed pod x envelope, excluding textile | 42 mm | 42 | 42 |
| Frozen closed pod y envelope, excluding textile | 36 mm | 36 | 36 |
| Frozen skin-side window face to outer lid face | 12 mm | 12 | 12 |
| Minimum printed base and side thickness around the separate window seats | 1.2 mm | 1.2 | 1.4 |
| Clearance per side at printed locating and module-seat features | 0.2 mm | 0.2 | 0.3 |
| Outer lid thickness | 1.5 mm | 1.5 | 2 |
| Free moulded silicone gasket thickness before compression | 1 mm | 1 | 1.2 |
| Designed closed-state compression of gasket and USB plug | 0.2 mm | 0.15 | 0.25 |
| Protected power-module long dimension, capped to preserve sensor clearance | 25 mm | 20 | 25 |
| Square TMP117 flex-module plan size, unverified | 10 mm | 8 | 10 |
| Single sock-fabric layer used at the sensing window and thermal model | 0.8 mm | 0.5 | 1.2 |
| Anodised aluminium thermal-window thickness | 0.6 mm | 0.5 | 0.8 |
| Minimum accessible exterior edge radius | 2 mm | 2 | 4 |
| Motif on the lid | 0 | 0 | 1 |
| Width | 7 mm | 5 | 8 |
| Depth | 0.3 mm | 0.2 | 0.3 |
| Motif (1 heart, 2 star, 3 moon) | 1 | 1 | 3 |

## Assumptions and limits

- The 42 x 36 x 12 mm envelope, 15 g limit and pocket arrangement come from the knowledge-base framework, not direct user dimensions.
- Each of the two TMP117 flex modules is assumed square and 1.6 mm high with an integral tail; sensor_board_size covers 8 to 10 mm. The second address 0x49 and both flex tails are unverified until procurement.
- K06 must be procured as one finished power module containing the nominal 3.7 V/100 mAh protected pack, series PPTC, thermal cut-off, leads and connector. It is 25 x 12 x 4 mm by default and 20 to 25 mm long; its protections, mass and dimensions require supplier evidence and measurement.
- Controller average 0.55 mA and peak 20 mA, plus 0.05 mA average and 2 mA peak for each of two sensors, are unverified design values at 10 s sampling, 2 s advertising and nominal 0 dBm. The virtual energy budget must be followed by finished-device current/runtime measurement.
- The 100 mA PPTC hold rating, 50 °C one-shot thermal cut-off, M1.4 screw stress area 1.15 mm², 20 N lid handling load and purchased-part densities/masses are unverified design assumptions.
- Anodised EN AW-6061 conductivity 167 W/(m K), thermal-pad conductivity 3 W/(m K), contact conductance 1000 W/(m² K), cotton 0.05 W/(m K), outside film coefficient 5 W/(m² K), total normal heat 3 mW and the FEM contacts/boundaries are unverified modelling assumptions. The outer sensor/window provides compensation only after the A-38 calibration matrix passes.
- The 31.7 mm small-parts cylinder diameter is explicitly unverified in the knowledge base. The virtual screen does not replace the correct physical gauge and accessible-component retention tests.
- The sock body and infant ankle are not dimensioned because no sourced size range is available. K10 is a simplified pocket/flap only; non-constriction and pressure require an instrumented physical-form trial before any child evaluation.
- The room station already exists in its own purchased case with a certified supply and is placed at least 1 m from the cot. It is excluded from the product BOM/circuit but included in software.
- The additive machine is assumed to offer PA12 SLS/MJF within 220 x 220 x 250 mm as stated in the knowledge base. Printing is external because the listed machine park has no internal 3D printer.
- All entries in machine_park.yaml are sample values (example: true); no real production workstation has been qualified.
- Default 28 °C and 36.5 °C thresholds, 15 min delays and contact heuristics are adjustable comfort assumptions, not sourced clinical limits. Absolute thresholds remain disabled unless ambient/fabric/contact calibration passes.
- The 48 °C/10 s fault-trial screening target and 100-cycle/3 mm textile-retention targets are engineering assumptions, not claims of compliance with a child-product standard.
- No manufacturer, price or newly researched standard designation is asserted; source identifiers [X], [T], [L], [N] and [F] refer to the links recorded in guidelines-baby-sock-sensor.md.
- The knowledge base narrows the user's notification goal for safety: the product reports a persistently cool foot and asks for a chest/neck check; it must not diagnose that the baby is too cold.
- FDA warning [F] in guidelines-baby-sock-sensor.md is carried into the product definition: false alarms, missed events, burns, skin reactions and false reassurance remain possible; this device does not prevent sudden infant death.
- Normal-operation thermal FEM is not a charger, short-circuit or battery-fault qualification. Independent pack/PPTC/thermal protection and separate physical fault testing remain necessary.
- Virtual small-parts, mass, clearance and interference checks do not prove screw pull-out, seam retention, print porosity, sweat/saliva ingress, textile comfort, skin reaction or real radio range.
- The 100 mA charger option on the controller is forbidden; only the default 50 mA configuration is compatible with the 0.5 C requirement for a 100 mAh pack.
- No conflict with an applicable project rule was found because rules.json contains no design rules; no parts library was available at /parts.
- E08 125 mA electronic overcurrent cut-off added while designing the circuit: Independent review found that the 100 mA-hold PPTC and pack-only 50 °C cut-off do not interrupt a 100–200 mA fault within 10 s; K06 needs an additional fast hardware overcurrent cut-off.
- E09 45 °C pack/controller thermal cut-off added while designing the circuit: Independent review found the existing pack-only 50 °C cut-off too high and not thermally coupled to the controller; K06 needs an additional 45 °C hardware cut-off coupled to both heat sources.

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
| [output/wiring.csv](output/wiring.csv) | Wiring list with colours and cross-sections |
| [assembly](assembly) | Assembly manual |
| [circuit.json](circuit.json) | Circuit |
| [software](software) | Program |
| [blocks](blocks) | Building blocks written by the AI |
| [agent_run.json](agent_run.json) | Log of the agent run |
| [knowledge](knowledge) | Expert knowledge for the agents |

STL, part files and the other sheets are created by the app when it builds the example.
