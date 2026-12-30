# Ventilation unit

**Large assemblies with collision check**

![Ventilation unit with open doors, filter and fan](../../../docs/images/samples/ventilation_unit.jpg)

The largest example, with frame, panels, doors, filter, heat exchanger and fan. The app checks every part against every other, calculates the strength of the motor console and the heat flow through the thermally broken frame, and moves the door. A flat roof and an intake on top were added later as changes.

> Purchased parts are dummies with sample values.

[Turn the model in 3D on the website](https://tommytomtom666.github.io/specproduce/examples/ventilation-unit/) · [All examples](../README.md)

## Task

> Ventilation unit with filter, fan, heat exchanger and doors. With production drawings. Frame thermally broken.

| Size | Mass | Pieces | Requirements met |
|---|---|---|---|
| 2006 × 863 × 903 mm | 301.8 kg | 310 | 18 of 21 |

## Two changes after the first design

Both changes were specified first and then built. They are options in the configurator and off by default, so the 3D model, drawings and results show the unit without them.

| Option | Why | What is added |
|---|---|---|
| Weatherproof with flat roof | Outdoors rain would collect on the level ceiling. | Roof of 2 mm sheet with a slope to the rear and drip edges, carried by three rails |
| Intake on top | Many sites have no room for a duct at the end of the unit. | Chamber in front of the filter, cut-out in ceiling and roof, collar and rain hood |

[Proposal for the flat roof](changes/1_weatherproof_flat_roof/proposal.md)

[Proposal for the intake on top](changes/2_intake_on_top/proposal.md)

## Requirements and results

SpecProduce checks everything that can be measured or calculated, and does so again for each new version.

| No. | Requirement | Kind | Target | Actual | Check | Result |
|---|---|---|---|---|---|---|
| A-01 | Filter, heat exchanger and fan are installed in this order | Fixed | – | – | Checked by eye | check by eye |
| A-02 | Doors for opening the filter and fan section | Fixed | ≥ 2 | 2 | Measured on the model | met |
| A-03 | Frame thermally broken: metal inside and outside do not touch anywhere | Fixed | ≥ 4 mm | 5 mm | Measured on the model | met |
| A-04 | Thermal bridging factor kb at the corner profile | Fixed | ≥ 0.75 | 0.929 | FEM | met |
| A-05 | Production drawings for all made parts, sheets with flat pattern | Fixed | – | – | Checked by eye | check by eye |
| A-06 | All bent parts comply with the bending rules | Fixed | ≤ 0 | 0 | Measured on the model | met |
| A-07 | No interference of the parts | Fixed | ≤ 1 mm³ | 0 mm³ | Measured on the model | met |
| A-08 | Air velocity at the filter in m/s | Fixed | ≤ 2.5 m/s | 1.98 m/s | Calculated | met |
| A-09 | Air velocity at the heat exchanger in m/s | Fixed | ≤ 2.5 m/s | 2.21 m/s | Calculated | met |
| A-10 | Post bends at most 4 mm/m at 1000 Pa, i.e. 2.7 mm at 680 mm | Fixed | ≤ 2.7 mm | 0.0647 mm | FEM | met |
| A-11 | Post at 1000 Pa: safety against yielding | Fixed | ≥ 1.5 | 36.2 | FEM | met |
| A-12 | Motor bracket at 2 g: safety against yielding | Fixed | ≥ 2 | 2.82 | FEM | met |
| A-13 | Side rail during crane lifting at 2 g: safety against yielding | Fixed | ≥ 2 | 2.5 | FEM | met |
| A-14 | Filter door opens at least 90 degrees with 20 N of hand force | Fixed | ≥ 90 ° | 101.3 ° | Motion simulation | met |
| A-15 | Filter door does not hit anything when opening | Fixed | ≤ 1 mm³ | 0 mm³ | Motion simulation | met |
| A-16 | Force per hinge in N | Fixed | ≤ 500 N | 90.6 N | Motion simulation | met |
| A-17 | Vibration force in the dampers at most 20 % of the unbalance force of 6.3 N | Fixed | ≤ 1.27 N | 0.496 N | Motion simulation | met |
| A-18 | Filter can be pulled out through the door: clearance in height | Fixed | ≥ 20 mm | 52 mm | Measured on the model | met |
| A-19 | Filter can be pulled out through the door: clearance in width | Fixed | ≥ 20 mm | 202 mm | Measured on the model | met |
| A-20 | Casing fits on a pallet 800 mm wide plus fittings | Wish | ≤ 900 mm | 863 mm | Measured on the model | met |
| A-21 | Casing airtight to the desired tightness class | Fixed | – | – | Trial on the real part | trial needed |

In addition, 6 main dimensions and quantities between the subassemblies are checked. All results are in [measurement.json](output/measurement.json).

The code was also built with 17 other sets of dimensions. 17 of them gave a valid model.

## Drawings

**Drawing sheet of the assembly** [PDF](output/drawing.pdf)

![Drawing sheet of the assembly](output/drawing.png)

**Section with dimensions** [PDF](output/drawing_section.pdf)

![Section with dimensions](output/drawing_section.png)

**Part sheet: Motor bracket** [PDF](output/drawing_K52.pdf)

![Part sheet: Motor bracket](output/drawing_K52.png)

**Flat pattern: Motor bracket** [PDF](output/flat_pattern_K52.pdf) [DXF](output/flat_pattern_K52_laser.dxf)

![Flat pattern: Motor bracket](output/flat_pattern_K52.png)

## Simulation

**Post at 1000 Pa negative pressure**: highest stress 4.42 MPa, numerical peak at support or load edge 6.28 MPa, deformation 0.0647 mm, safety 36.2.

Ends clamped, panels themselves do not contribute

![Post at 1000 Pa negative pressure](output/fem_upright.png)

**Motor bracket at 2 g**: highest stress 83.2 MPa, deformation 0.58 mm, safety 2.82.

Dampers as rigid feet, motor bolted as a solid cylinder

![Motor bracket at 2 g](output/fem_motor_bracket.png)

**Side rail during crane lifting at 2 g**: highest stress 93.8 MPa, numerical peak at support or load edge 322.7 MPa, deformation 2.94 mm, safety 2.5.

Unit mass 302 kg from the model, load evenly on the top flange

![Side rail during crane lifting at 2 g](output/fem_base_frame.png)

**Thermal bridge corner profile, PA strips**: heat flow 0.107 W, thermal bridging factor kb 0.929, coldest spot inside 14.4 °C.

20 °C inside, 0 °C outside, heat transfer 8 and 23 W/(m² K), air in the chambers 0.1 W/(m K)

![Thermal bridge corner profile, PA strips](output/fem_heat.png)

**Thermal bridge corner profile, aluminium strips for comparison**: heat flow 0.221 W, thermal bridging factor kb 0.777, coldest spot inside 5.61 °C.

20 °C inside, 0 °C outside, heat transfer 8 and 23 W/(m² K), air in the chambers 0.1 W/(m K)

![Thermal bridge corner profile, aluminium strips for comparison](output/fem_heat_without.png)

**Motion in MuJoCo**

- Open filter door by hand. Hand force 20 N over 0.7 s, friction hinges with 3 Nm in total and damping 2 Nm s so that the door does not hit the stop
- Fan on vibration dampers. Balance quality G 6.3, 2400 rpm, excitation 6.3 N, per damper 22 N/mm, sideways as in height

## Bill of materials

<details><summary>Show all items</summary>

| Item | Qty | Name | Material | Mass in kg |
|---|---|---|---|---|
| 1 | 4 | Outer profile lengthwise | EN AW-6060 T66 | 9.42 |
| 2 | 4 | Outer profile crosswise | EN AW-6060 T66 | 3.41 |
| 3 | 4 | Outer profile vertical | EN AW-6060 T66 | 3.41 |
| 4 | 4 | Inner profile lengthwise | EN AW-6060 T66 | 5.6 |
| 5 | 4 | Inner profile crosswise | EN AW-6060 T66 | 1.98 |
| 6 | 4 | Inner profile vertical | EN AW-6060 T66 | 2 |
| 7 | 40 | Insulating strip | PA66 GF25 | 3.06 |
| 8 | 4 | Post outside | EN AW-6060 T66 | 1.94 |
| 9 | 4 | Post inside | EN AW-6060 T66 | 2.73 |
| 10 | 4 | Rail outside | EN AW-6060 T66 | 1.94 |
| 11 | 4 | Rail inside | EN AW-6060 T66 | 2.73 |
| 12 | 8 | Corner node | PA6 GF30 | 2.95 |
| 13 | 16 | Post connector | EN AW-6060 | 1.31 |
| 14 | 3 | Panel filter section, outer sheet | DX51D+Z275 | 9.4 |
| 15 | 3 | Panel filter section, inner sheet | DX51D+Z275 | 9.4 |
| 16 | 3 | Panel coil section, outer sheet | DX51D+Z275 | 8.9 |
| 17 | 3 | Panel coil section, inner sheet | DX51D+Z275 | 8.9 |
| 18 | 3 | Panel fan section, outer sheet | DX51D+Z275 | 12.8 |
| 19 | 3 | Panel fan section, inner sheet | DX51D+Z275 | 12.8 |
| 20 | 1 | Panel pipe connection, outer sheet | DX51D+Z275 | 2.92 |
| 21 | 1 | Panel pipe connection, inner sheet | DX51D+Z275 | 2.92 |
| 22 | 1 | Filter door, outer sheet | DX51D+Z275 | 3.12 |
| 23 | 1 | Filter door, inner sheet | DX51D+Z275 | 3.12 |
| 24 | 1 | Fan door, outer sheet | DX51D+Z275 | 4.24 |
| 25 | 1 | Fan door, inner sheet | DX51D+Z275 | 4.24 |
| 26 | 2 | End panel, outer sheet | DX51D+Z275 | 4.02 |
| 27 | 2 | End panel, inner sheet | DX51D+Z275 | 4.02 |
| 28 | 14 | Insulating core | Mineral wool | 19.4 |
| 29 | 14 | Edge strip | PVC-U | 0.994 |
| 30 | 14 | Perimeter seal | EPDM | 1.88 |
| 31 | 72 | Panel clamp | 1.4301 | 1.44 |
| 32 | 4 | Hinge, frame part | 1.4301 | 0.286 |
| 33 | 4 | Hinge, door part | 1.4301 | 0.362 |
| 34 | 4 | Lever latch | PA6 GF30 | 0.228 |
| 35 | 2 | Base frame side rail | S235JR, galvanised | 15.9 |
| 36 | 4 | Base frame cross member | S235JR, galvanised | 10.3 |
| 37 | 1 | Compact filter 592 × 592 × 292 | Glass fibre, plastic | 6.14 |
| 38 | 1 | Filter wall | DX51D+Z275 | 2.44 |
| 39 | 1 | Filter support | DX51D+Z275 | 2.98 |
| 40 | 4 | Filter clamp | 1.4301 | 0.674 |
| 41 | 12 | Sealing strip partition | EPDM | 1.29 |
| 42 | 1 | Heat exchanger | Cu/Al | 50.6 |
| 43 | 1 | Coil wall | DX51D+Z275 | 2.57 |
| 44 | 1 | Condensate tray | 1.4301 | 3.27 |
| 45 | 2 | Tray support | DX51D+Z275 | 2.28 |
| 46 | 1 | Condensate drain | 1.4301 | 0.47 |
| 47 | 3 | Pipe penetration | PA6 | 0.279 |
| 48 | 1 | Fan wall | DX51D+Z275 | 7.54 |
| 49 | 1 | Inlet cone | DX51D+Z275 | 1.63 |
| 50 | 1 | Impeller 355 | Aluminium | 2.7 |
| 51 | 1 | Motor | Mixed | 15 |
| 52 | 1 | Motor bracket | S235JR, galvanised | 4 |
| 53 | 1 | Base plate | S235JR, galvanised | 4.66 |
| 54 | 4 | Vibration damper | NR/steel | 0.18 |
| 55 | 2 | Cross member fan | DX51D+Z275 | 4.2 |
| 56 | 2 | Reveal | PVC-U | 0.835 |
| 57 | 2 | Duct connection frame | DX51D+Z275 | 2.79 |
| 58 | 2 | Gusset plate | S235JR, galvanised | 1.22 |

</details>

## Parameters

These dimensions can be changed in the configurator without a language model.

| Parameter | Value | From | To |
|---|---|---|---|
| Length of filter section | 620 mm | 600 | 800 |
| Length of coil section | 560 mm | 520 | 700 |
| Length of fan section | 820 mm | 790 | 1,100 |
| Width and height of the casing | 800 mm | 800 | 1,000 |
| Height of base frame | 100 mm | 90 | 160 |
| Air volume | 2,500 m³/h | 1,000 | 2,800 |

## Assumptions and limits

- Air volume 2500 m³/h, unit size 2000 × 800 × 800 mm plus 100 mm base frame. You had not given any values.
- Test pressure 1000 Pa and limit 4 mm/m assumed as in casing class D1.
- Heating from 0 to 25 °C with water, which gives about 21 kW.
- Pressure rise 550 Pa and overall efficiency 0.55 for the fan.
- Indoor installation, no roof, no weather protection.
- Panels 50 mm with mineral wool, sheets 1 mm.
- All purchased parts are placeholders in common sizes, not manufacturer models.
- Material values and bending rules are common guide values from expert knowledge, not backed by data sheets.
- Doors on the fan section need access protection: can only be opened with a tool or with a safety switch. Neither is modelled.
- The corners of the bent parts are open. Weld the condensate tray watertight, seal partitions and panels.
- The corner node is drawn as a solid body. For injection moulding it has to be cored out.
- Not included: control, wiring, service switch, screws and rivets, siphon.
- The thermal calculation only looks at the corner profile, not the whole unit. Doors, corners and penetrations are worse.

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
| [changes](changes) | Accepted changes with proposal and tasks |
| [parts](parts) | Purchased parts with data |
| [knowledge](knowledge) | Expert knowledge for the agents |

STL, part files and the other sheets are created by the app when it builds the example.
