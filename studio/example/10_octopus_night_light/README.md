# Octopus night light

**Mechanics, circuit and software in one design**

![Octopus night light, closed and glowing on the left, taken apart with camera and electronics on the right](../../../docs/images/samples/octopus_night_light.jpg)

A night light for the baby's room that also sends picture and sound into the home network. Eleven different parts come from the 3D printer. Inside are a Raspberry Pi, camera, microphone and battery. Housing, circuit diagram, wiring and program follow the same specification.

> This is a design that has not been built. It is not a tested baby monitor and does not replace supervision of the baby.

[Turn the model in 3D on the website](https://tommytomtom666.github.io/specproduce/examples/octopus-night-light/) · [All examples](../README.md)

## Task

> A cute night light for a baby in the shape of an octopus, made for 3D printing. A round, friendly head that glows softly, a smiling face and eight curled arms on which it stands firmly. Inside are a Raspberry Pi, a camera, a microphone and a rechargeable battery, so that it also works as a baby monitor without a cable. Complete assembly: printed parts, purchased electronics, screws, battery compartment, camera window, sound openings, light diffuser, switch and charging port. The framework, the technical values and the safety requirements are in the knowledge base (guidelines-night-light.md). Verify virtually whatever can be verified: runtime, heat inside the housing with FEM, tipping stability, strength of an arm, field of view of the camera, and that every printed part fits the printer.

| Size | Mass | Pieces | Requirements met |
|---|---|---|---|
| 191 × 172 × 165 mm | 0.847 kg | 106 | 54 of 69 |

## What has been checked and what has not

The agents of the app worked out the concept, the base body, the power supply and the head in a real run, until the API credit was used up. Claude finished the rest in the project. The answers of the two agents for circuit and software were written in advance.

| Area | Checked | Still open |
|---|---|---|
| Housing | Dimensions, collisions, strength of an arm, heat and tipping by calculation | Printing, assembly, drop and temperature on the real device |
| Circuit | Connections, voltages and currents by rules, on paper | Data sheets of the chosen parts, measurements on the device |
| Program | Automatic tests with a simulated device | Run on a real Raspberry Pi |
| Safety | No test against standards | Electrical safety, radio, battery and child safety |

## Requirements and results

SpecProduce checks everything that can be measured or calculated, and does so again for each new version.

| No. | Requirement | Kind | Target | Actual | Check | Result |
|---|---|---|---|---|---|---|
| A-01 | Looks like a cute octopus: round head, two eyes, smiling mouth, eight arms with curled tips | Fixed | – | – | Checked by eye | check by eye |
| A-02 | Eight arms | Fixed | = 8 | 8 | Measured on the model | met |
| A-03 | Raspberry Pi, camera, microphone and rechargeable battery are inside, together with switch, charging port and light board | Fixed | – | – | Checked by eye | check by eye |
| A-04 | Runtime at least 10 h with light, infrared and camera on, new battery | Minimum | ≥ 10 h | 11 h | Calculated | met |
| A-05 | Current peak stays below the 2.5 A output of the battery pack | Fixed | ≤ 2.5 A | 1.67 A | Calculated | met |
| A-06 | Battery at most 45 °C in operation at 25 °C room temperature | Fixed | ≤ 45 °C | 43.8 °C | FEM | met |
| A-07 | Outer surface at most 40 °C in operation at 25 °C room temperature | Fixed | ≤ 40 °C | 39.5 °C | FEM | met |
| A-08 | Hand calculation confirms the battery temperature in operation | Fixed | ≤ 45 °C | 38.6 °C | Calculated | met |
| A-09 | Battery at most 45 °C while charging with the device switched off | Fixed | ≤ 45 °C | 41.4 °C | Calculated | met |
| A-10 | When completely covered, the device cools down after the shutdown by the software | Fixed | ≤ 45 °C | 30.6 °C | Calculated | met |
| A-11 | Camera at most 50 °C in its closed module | Fixed | ≤ 50 °C | 48.4 °C | Calculated | met |
| A-12 | Air inlets in the floor at least 1000 mm² in total | Minimum | ≥ 1,000 mm² | 1,597 mm² | Measured on the model | met |
| A-13 | Air outlets under the head overhang at least 1000 mm² in total | Minimum | ≥ 1,000 mm² | 1,822 mm² | Measured on the model | met |
| A-14 | Ventilation slots too narrow for a child's finger | Fixed | ≤ 3 mm | 3 mm | Measured on the model | met |
| A-15 | A fabric on top cannot close all ventilation openings | Fixed | – | – | Checked by eye | check by eye |
| A-16 | Stands firmly: static tipping angle at least 30 degrees | Minimum | ≥ 30 ° | 57.2 ° | Calculated | met |
| A-17 | Tips only at a horizontal force of at least 2 N at the top of the head | Minimum | ≥ 2 N | 3.64 N | Calculated | met |
| A-18 | All eight feet touch the shelf | Fixed | ≤ 0.1 mm | 0 mm | Measured on the model | met |
| A-19 | Arm carries 50 N at the tip, vertically or sideways, with safety 4 against yielding | Minimum | ≥ 4 | 4.38 | FEM | met |
| A-20 | Arm gives way by at most 1 mm at 50 N | Minimum | ≤ 1 mm | 0.824 mm | FEM | met |
| A-21 | Camera sees the whole width of a 1200 x 600 mm mattress from 1 m | Fixed | ≥ 5 ° | 22.5 ° | Calculated | met |
| A-22 | Camera sees the whole depth of a 1200 x 600 mm mattress from 1 m | Fixed | ≥ 5 ° | 17.5 ° | Calculated | met |
| A-23 | Shelf edge does not hide the mattress when the front arms stand up to 50 mm behind it | Minimum | ≥ 50 mm | 125.2 mm | Calculated | met |
| A-24 | Camera has a captive mechanical cover that closes the lens completely and leaves the view free when open | Fixed | 2 scenarios | 2 met | Scenarios | met |
| A-25 | No light from the head reaches the camera | Fixed | – | – | Checked by eye | check by eye |
| A-26 | Infrared light on the mattress at least 5 mW/m² | Minimum | ≥ 5 mW/m² | 5.25 mW/m² | Calculated | met |
| A-27 | Baby is recognisable in the night picture and audible | Fixed | – | – | Trial on the real part | trial needed |
| A-28 | Head glows evenly, no LED is directly visible | Fixed | – | – | Checked by eye | check by eye |
| A-29 | Warm white or amber light, dimmable | Fixed | – | – | Software tests | met |
| A-30 | Eyes, mouth and camera slider are held from inside by an overlap of at least 1.5 mm | Fixed | ≥ 1.5 mm | 1.7 mm | Measured on the model | met |
| A-31 | Device only opens with a tool, the four head screws stay captive | Fixed | – | – | Checked by eye | check by eye |
| A-32 | Outer edges of the printed parts rounded with at least 2 mm | Fixed | ≥ 2 mm | 2 mm | Measured on the model | met |
| A-33 | No finger trap between the arms | Fixed | ≥ 14 mm | 16.1 mm | Measured on the model | met |
| A-34 | Every printed part fits the build volume of 220 x 220 x 250 mm with 5 mm of space on each side | Fixed | ≥ 5 mm | 23.8 mm | Measured on the model | met |
| A-35 | Printed walls at least 2 mm thick | Fixed | ≥ 2 mm | 2 mm | Measured on the model | met |
| A-36 | Every printed part has one flat print face | Fixed | ≥ 150 mm² | 283.5 mm² | Measured on the model | met |
| A-37 | Few supports: only the crown inside the head needs them | Wish | – | – | Checked by eye | check by eye |
| A-38 | Clearance between joined printed parts 0.3 mm | Fixed | ≥ 0.3 mm | 0.3 mm | Measured on the model | met |
| A-39 | At most 200 mm across the arms | Fixed | ≤ 200 mm | 190.7 mm | Measured on the model | met |
| A-40 | At least 160 mm across the arms | Fixed | ≥ 160 mm | 190.7 mm | Measured on the model | met |
| A-41 | At least 150 mm high | Fixed | ≥ 150 mm | 165 mm | Measured on the model | met |
| A-42 | At most 200 mm high | Fixed | ≤ 200 mm | 165 mm | Measured on the model | met |
| A-43 | Mass below 1 kg | Fixed | ≤ 1 kg | 0.847 kg | Measured on the model | met |
| A-44 | Parts do not interfere | Fixed | ≤ 1 mm³ | 0.01 mm³ | Measured on the model | met |
| A-45 | Largest and smallest permissible battery pack fit | Fixed | 2 scenarios | 2 met | Scenarios | met |
| A-46 | At least 15 mm of space for the angled plug at the battery pack | Fixed | ≥ 15 mm | 17.8 mm | Measured on the model | met |
| A-47 | Switch and charging port are accessible at the back between two arms | Fixed | ≥ 20 mm | 42.9 mm | Measured on the model | met |
| A-48 | Camera screws can be reached with a short tool through the head opening | Fixed | ≥ 60 mm | 122.5 mm | Measured on the model | met |
| A-49 | Head screws hold a pull of 100 N on the head with safety 3 | Minimum | ≥ 3 | 10 | Calculated | met |
| A-50 | Battery straps hold the pack at 10 g with safety 3 | Minimum | ≥ 3 | 13.6 | Calculated | met |
| A-51 | Deck, bezel and foot screws hold with safety 3 | Minimum | ≥ 3 | 4 | Calculated | met |
| A-52 | Safety notes are readable on the device | Fixed | – | – | Checked by eye | check by eye |
| A-53 | Sound openings in front of the microphone, at most 2 mm wide | Fixed | ≤ 2 mm | 1.5 mm | Measured on the model | met |
| A-54 | Temperature sensor on the battery pack triggers alarm and shutdown | Fixed | – | – | Checked by eye | check by eye |
| A-55 | Survives a fall from the shelf without releasing the battery | Wish | – | – | Trial on the real part | trial needed |
| A-56 | Charging is limited by hardware: no charging during operation, at most 1.5 A, a thermal cut-out in the output line and one in the charging line | Fixed | – | – | Checked in the circuit | met |
| A-57 | App raises an alarm when the stream stops, the battery runs low or the battery gets too warm | Fixed | – | – | Software tests | met |
| A-58 | Measured runtime and temperatures confirm the calculation | Fixed | – | – | Trial on the real part | trial needed |
| A-59 | Raspberry Pi processor at most 75 °C in operation | Fixed | ≤ 75 °C | 66.8 °C | Calculated | met |
| A-60 | A light at the back shows whether the battery is charging or full | Fixed | – | – | Checked by eye | check by eye |
| A-61 | Camera module fits at both ends of its height range | Fixed | 2 scenarios | 2 met | Scenarios | met |
| A-62 | The battery stops the device at 50 °C, also without network and camera | Fixed | – | – | Software tests | met |
| A-63 | The 5 V supply keeps at least 20 % reserve at peak load | Fixed | ≥ 20 % | 34.4 % | Checked in the circuit | met |
| A-64 | The currents of the circuit give at least 10 h of running time | Minimum | ≥ 10 h | 11 h | Checked in the circuit | met |
| A-65 | Nobody without the password sees picture, hears sound or changes anything | Fixed | – | – | Software tests | met |
| A-66 | Light is warm and does not flicker, picture and sound arrive on the phone | Fixed | – | – | Trial on the real part | trial needed |
| A-67 | The program comes back by itself after a power cut or crash | Fixed | – | – | Trial on the real part | trial needed |
| ERC | Circuit without defects: connections, voltages, currents, wires | Fixed | – | – | Checked in the circuit | met |
| SW | All software tests pass with the simulated device | Fixed | – | – | Software tests | met |

In addition, 20 main dimensions and quantities between the subassemblies are checked. All results are in [measurement.json](output/measurement.json).

The code was also built with 69 other sets of dimensions. 69 of them gave a valid model.

## Drawings

**Drawing sheet of the assembly** [PDF](output/drawing.pdf)

![Drawing sheet of the assembly](output/drawing.png)

**Section with dimensions** [PDF](output/drawing_section.pdf)

![Section with dimensions](output/drawing_section.png)

**Circuit diagram** [PDF](output/schematic.pdf)

![Circuit diagram](output/schematic.png)

**Part sheet: Camera bezel** [PDF](output/drawing_K23.pdf)

![Part sheet: Camera bezel](output/drawing_K23.png)

## Simulation

**Arms under 50 N at the tip, downwards and sideways**: highest stress 10.3 MPa, deformation 0.824 mm, safety 4.38.

PETG solid, E = 2000 MPa. Held only at the top of the four screw columns where the head is clamped, no support by feet or deck. Wall, floor and vent slots modelled, the six unloaded arms, the spiral grooves and the engraving left out.

![Arms under 50 N at the tip, downwards and sideways](output/fem_arm.png)

**Base body in operation, vents 51 mW/K**: hottest spot of the battery 43.8 °C, warmest spot of the housing 39.5 °C.

Room 25 °C, outside 9 W/(m² K), floor over the 3 mm gap 1.2 W/(m² K), inner air as a solid with 0.12 W/(m K), head air 35.5 °C from the two-zone balance, pack 1 W/(m K). Vents as eight cooled columns, resistance of the air around them deducted. Arms, posts, straps and slots left out. Inner temperature = top of the pack under the Pi, its hottest spot, outer = wall and floor.

![Base body in operation, vents 51 mW/K](output/fem_heat.png)

**Base body in operation, vents 103 mW/K**: hottest spot of the battery 41.7 °C, warmest spot of the housing 38.4 °C.

Room 25 °C, outside 9 W/(m² K), floor over the 3 mm gap 1.2 W/(m² K), inner air as a solid with 0.12 W/(m K), head air 35.3 °C from the two-zone balance, pack 1 W/(m K). Vents as eight cooled columns, resistance of the air around them deducted. Arms, posts, straps and slots left out. Inner temperature = top of the pack under the Pi, its hottest spot, outer = wall and floor.

![Base body in operation, vents 103 mW/K](output/fem_heat_full.png)

## Bill of materials

<details><summary>Show all items</summary>

| Item | Qty | Name | Material | Mass in kg |
|---|---|---|---|---|
| 1 | 1 | Base body with eight arms | PETG, coral | 0.257 |
| 2 | 8 | Rubber foot, screw-on | Rubber | 0.0028 |
| 3 | 8 | Foot screw 3 x 10, thread-forming | Stainless steel A2 | 0.0052 |
| 4 | 4 | Heat-set insert M3, battery straps | Brass | 0.0023 |
| 5 | 4 | Head screw M3 x 16 | Stainless steel A2 | 0.0045 |
| 6 | 4 | Retaining washer M3 | Polyamide | 0.0001 |
| 7 | 1 | Battery pack 10 Ah, 5 V output | Lithium-ion pack, mixed | 0.189 |
| 8 | 2 | Battery strap | PETG, white | 0.0163 |
| 9 | 4 | Strap screw M3 x 10 | Stainless steel A2 | 0.0035 |
| 10 | 1 | Changeover switch, two poles, 3 A | Plastic, copper | 0.0053 |
| 11 | 1 | USB-C charging port with lead | Plastic, copper | 0.0033 |
| 12 | 1 | Head shell | PETG, translucent white | 0.151 |
| 13 | 1 | Mouth with sound holes | PETG, black | 0.0045 |
| 14 | 2 | Eye | PETG, black | 0.007 |
| 15 | 1 | Microphone board, digital | Printed circuit board | 0.001 |
| 16 | 8 | Heat-set insert M3, head | Brass | 0.0046 |
| 17 | 1 | Deck | PETG, white opaque | 0.0488 |
| 18 | 1 | Raspberry Pi Zero 2 W | Printed circuit board | 0.0131 |
| 19 | 1 | Light board with LED ring | Printed circuit board | 0.0083 |
| 20 | 1 | Inner diffuser | PETG, translucent white | 0.0162 |
| 21 | 4 | Deck screw M3 x 8 | Stainless steel A2 | 0.0035 |
| 22 | 3 | Light screw M2.5 x 8, thread-forming | Stainless steel A2 | 0.0013 |
| 23 | 1 | Camera bezel | PETG, white | 0.01 |
| 24 | 1 | Camera slider | PETG, coral | 0.0012 |
| 25 | 1 | Clear pane 46 x 25 x 2 | PMMA, clear | 0.0027 |
| 26 | 1 | Camera Module 3 Wide NoIR | Printed circuit board | 0.0017 |
| 27 | 1 | Camera hood | PETG, black | 0.014 |
| 28 | 2 | Infrared LED 5 mm | Epoxy, copper | 0.0005 |
| 29 | 4 | Heat-set insert M2.5 | Brass | 0.0015 |
| 30 | 4 | Bezel screw M2.5 x 10 | Stainless steel A2 | 0.0022 |
| 31 | 6 | Camera screw M2 x 6, thread-forming | Stainless steel A2 | 0.0014 |
| 32 | 1 | Camera ribbon 22 to 15 pins, 150 mm | Polyimide, copper | 0.0007 |
| 33 | 1 | Cable set with fuse, plugs, connectors | Copper, PVC | 0.0173 |
| 34 | 1 | Temperature sensor DS18B20 | Plastic, copper | 0.0001 |
| 35 | 1 | Power board, 1.5 A charge limit | Printed circuit board | 0.0029 |
| 36 | 2 | Thermal cut-out 55 °C, self-resetting | Plastic, copper | 0.0019 |
| 37 | 1 | Charge indicator LED 3 mm | Epoxy, copper | 0.0001 |
| 38 | 1 | Heat spreader | EN AW-5754 | 0.0265 |
| 39 | 4 | Spacer sleeve M2.5 x 3.5 | Polyamide | 0.0002 |
| 40 | 4 | Pi screw M2.5 x 12, thread-forming | Stainless steel A2 | 0.0022 |
| 41 | 1 | Thermal pad 3.5 mm | Silicone, filled | 0.0079 |
| 42 | 1 | Memory card microSD | Plastic | 0.0002 |
| 43 | 2 | Foam strip 1 mm, self-adhesive | EPDM foam, soft | 0.0003 |
| 44 | 1 | Foam ring, microphone, 7 x 4 mm | PU foam, self-adhesive | 0 |
| 45 | 2 | Cheek | PETG, coral | 0.0027 |

</details>

## Parameters

These dimensions can be changed in the configurator without a language model.

| Parameter | Value | From | To |
|---|---|---|---|
| Diameter of the circle around the arm tips | 200 | 190 | 205 |
| Width of an arm | 18 | 18 | 20 |
| Diameter of the rolled-up arm tip before its flat underside is cut | 26 | 26 | 30 |
| Outer diameter of the base body and of the head rim at the joint | 132 | 130 | 134 |
| Largest outer diameter of the head | 148 | 144 | 152 |
| Total height from the shelf to the top of the head | 165 | 162 | 180 |
| Height of the joint between base body and head above the shelf | 58 | 56 | 58 |
| Wall and floor thickness of the base body | 3 | 2.6 | 3 |
| Wall thickness of the translucent head | 2.4 | 2 | 2.8 |
| Length of the battery pack along x | 94 | 85 | 96 |
| Width of the battery pack along y | 62 | 55 | 66 |
| Height of the battery pack | 24 | 20 | 26 |
| Capacity of the battery pack at 3.7 V | 10 Ah | 9.5 | 12 |
| Height of the camera axis at the lens above the shelf | 86 | 85 | 88 |
| Downward tilt of the camera | 15 ° | 10 | 20 |
| Hole distance of the camera board across, unverified | 21 | 20 | 22 |
| Hole distance of the camera board in height, unverified | 12.5 | 12 | 13.5 |
| Position of the camera slider: 1 open, 0 closed | 1 - | 0 | 1 |
| Hole distance of the Raspberry Pi lengthwise, unverified | 58 | 57 | 59 |
| Hole distance of the Raspberry Pi crosswise, unverified | 23 | 22 | 24 |
| Diameter of the light board, unverified | 50 | 40 | 54 |
| Width of the microphone board, unverified | 16 | 12 | 20 |
| Height of the microphone board, unverified | 13 | 10 | 14 |
| Width of the switch cut-out, unverified | 19 | 12 | 20 |
| Height of the switch cut-out, unverified | 13 | 10 | 14 |
| Width of the charging port cut-out, unverified | 14 | 9 | 16 |
| Height of the charging port cut-out, unverified | 8 | 4 | 9 |
| Average power of the Raspberry Pi with WiFi | 1.5 W | 1 | 1.7 |
| Additional power for camera and video stream, unverified | 0.7 W | 0.4 | 0.9 |
| Power of the warm LEDs in night operation | 0.3 W | 0 | 0.5 |
| Power of the infrared LEDs including series resistor | 0.3 W | 0 | 0.4 |
| Power of microphone and temperature sensor | 0.05 W | 0 | 0.1 |
| Charging power, 5 V with at most 1.5 A | 7.5 W | 5 | 7.5 |
| Horizontal distance from the camera to the near mattress edge | 1,000 | 1,000 | 1,200 |
| Height of the camera above the mattress | 600 | 300 | 750 |

## Assumptions and limits

- Everything in the framework of guidelines-night-light.md except octopus shape, baby night light, battery, Raspberry Pi, camera, microphone and 3D printing is assumed, not specified by the user.
- The device stands on a shelf 1 m from the cot, the camera is 600 mm above the mattress and the long side of the mattress faces the device.
- Infrared light and a camera without infrared filter are needed because the dimmed night light does not light the cot reliably from 1 m.
- Night operation: light 0.3 W, infrared 0.3 W, Raspberry Pi with WiFi 1.5 W, camera and stream 0.7 W, microphone and sensor 0.05 W.
- 85 % of the nominal battery energy reaches the 5 V side. The pack delivers at least 2.5 A, does not switch off at 0.5 A and starts when the switch is closed.
- Pack size 94 x 62 x 24 mm and mass about 190 g are assumed for 10 Ah.
- Hole positions of Raspberry Pi (58 x 23 mm) and camera (21 x 12.5 mm) and the sizes of microphone, light board, switch and charging port are unverified and set as parameters.
- PETG: density 1270 kg/m³, yield strength 45 MPa, thermal conductivity 0.2 W/(mK), unverified.
- Pull-out force per heat-set insert: M3 250 N, M2.5 150 N, thread-forming 3 mm screw 200 N, unverified.
- Heat transfer coefficients: outside 9, inside 6 W/(m²K). 0.4 W of the stream power arises in the Raspberry Pi and 0.3 W in the camera, unverified. The two infrared LEDs radiate about 30 mW each in a cone of ±35 degrees, unverified.
- Permissible temperatures: camera 50 °C, Raspberry Pi processor 75 °C, battery pack 60 °C while discharging, unverified. The battery target of 45 °C still applies in normal operation.
- Loads assumed: 50 N on one arm, 100 N pull on the head, 50 N pull on bezel or foot, 10 g on the battery.
- Openings between arms from 14 mm count as no finger trap, slots up to 3 mm as too narrow for a finger, unverified.
- Light is dimmed from the app. The switch has two positions: operation, or off and charging.
- The machine park contains sample values. It lists 3D printing only as subcontracting without a build volume, so the build volume from the knowledge base applies.
- The pack takes 1.5 A when D+ and D- are joined in the plug and puts out 5 V at up to 2.5 A, unverified.
- Polymer fuse with 2.5 A at 23 °C holds about 1.9 A at 50 °C, unverified.
- Runtime falls with ageing: below about 91 % of the original capacity, 10 h are no longer reached. At 80 % it is about 8.8 h. Then dim the light or replace the pack.
- Limits of the power parameters hold for one change at a time. If several are raised together, the sum must stay below 3.14 W, otherwise A-04 fails. At cot_distance above about 1050 mm the infrared target A-26 needs more power or a narrower beam.
- Consumables without a component number: foam tape for the light seals, small dots of glue at eyes and mouth. A 5 V charger with USB-C cable is needed but not included.
- The project folder has no parts library. All purchased parts are described neutrally and must be checked against data sheets before printing.
- The rulebook /rules.json contains no rules. Proposal: if batt_h exceeds 26 mm, raise split_z by the same amount. If p_pi + p_stream exceeds 2.5 W, enlarge the heat spreader and recalculate the vents.
- The camera slider is 1.5 mm thick, thinner than the 2 mm wall of the knowledge base. Every additional millimetre in front of the lens needs a larger opening. It is guided on both long sides.
- Under a blanket with the device running, the hand calculation gives about 62 °C at the battery. The software warns at 47 °C and shuts down at 50 °C. Independently, the thermal cut-outs open at 55 °C, also while charging. The pack needs its own temperature protection as well.
- The software must run from a write-protected file system, because the switch cuts the power without a shutdown.
- The power board limits charging to 1.5 A, because at 10 W the battery would reach about 47 °C. A full charge takes about 6 h. Without the changeover switch, charging during operation would exceed the battery target.
- Electrical safety, radio, battery and optical radiation have not been tested against standards. The design is for personal use and does not replace supervision of the baby.
- Printed parts are calculated as solid. With partial infill the device becomes lighter, the arms should be printed with at least four perimeters.
- K43 Foam strip 1 mm, self-adhesive added while designing: The analysis puts 1 mm of soft foam under each strap, but no component existed. Without it the straps leave 1 mm of air and the pack is loose.
- K44 Foam ring, microphone, 7 x 4 mm added while designing: The analysis seals the microphone against the mouth with a foam ring, but the parts list has none. Without it the microphone picks up noise from inside the head.
- The agents of the app worked out concept, coarse model, base body, power supply and head until the OpenRouter credit was used up. Claude finished electronics deck, camera module, face, arms and final assembly in the project thread. No independent review agent has seen the finished model.
- The heat case names the hottest spot of the pack fem_heat_t_inner_min_c and the housing fem_heat_t_outer_max_c, because the solver has fixed names for its results. The film coefficients and the vent flow are estimates, trial A-58 decides.
- The two recesses in each eye are filled with white acrylic paint. Cheeks (K45) and eyes are flush, held by a flange inside.
- The standard size was checked for closed print meshes. At some limits of the parameters (for example neck_d 130 or 134, head_d 152, total_h 180, split_z 56) the solid of the camera hood K27 is valid, but its mesh has gaps. Repair the print file there or check it in the slicer.
- K34 grew from 1 mm to 4 mm: a DS18B20 in its usual housing does not fit under the strap. It now lies beside the thermal cut-outs on the pack.
- The alarm of the page only works while the page is open and the screen of the phone is on. It does not replace a certified baby monitor.
- Circuit and software were checked on paper and with a simulated device, not on real hardware.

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
| [circuit.json](circuit.json) | Circuit |
| [software](software) | Program for the Raspberry Pi |
| [knowledge](knowledge) | Expert knowledge for the agents |

STL, part files and the other sheets are created by the app when it builds the example.
