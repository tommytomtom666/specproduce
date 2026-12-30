# Linear axis

**Swap purchased parts**

![Two linear axes with different stepper motors](../../../docs/images/samples/linear_axis.jpg)

Eight purchased parts are in the parts library as STEP files with values from data sheets. The plates and the bracket are designed around them. Choose the stronger NEMA 23 motor, and hole pattern, plate and axis height follow. If the coupling no longer fits the shaft, the check says so.

> The STEP models of the purchased parts are simplified rebuilds from data sheet dimensions.

[Turn the model in 3D on the website](https://tommytomtom666.github.io/specproduce/examples/linear-axis/) · [All examples](../README.md)

## Task

> A motorised linear axis made from the purchased parts I uploaded to the parts library. The carriage should move about 3 kg over at least 150 mm. All brackets and plates should fit the uploaded parts.

| Size | Mass | Pieces | Requirements met |
|---|---|---|---|
| 482 × 126 × 69 mm | 3.49 kg | 22 | 15 of 16 |

## Swap a purchased part

The configurator offers every part of the library that fits the same place. The dimensions come from its data record, so the neighbouring parts follow. Two swaps are prepared.

| Part | Installed | Alternative | What follows |
|---|---|---|---|
| Stepper motor | NEMA 17 | NEMA 23 | Hole pattern, motor plate and axis height |
| Coupling | 5 × 8 mm | 6.35 × 8 mm | Bore for the thicker motor shaft |

[Data records and STEP files of the purchased parts](parts)

## Requirements and results

SpecProduce checks everything that can be measured or calculated, and does so again for each new version.

| No. | Requirement | Kind | Target | Actual | Check | Result |
|---|---|---|---|---|---|---|
| A-01 | The uploaded purchased parts are installed and not rebuilt | Fixed | – | – | Checked by eye | check by eye |
| A-02 | Every screw hole of the made parts meets the hole in the uploaded model | Fixed | ≤ 0.05 mm | 0 mm | Measured on the model | met |
| A-03 | Parts do not interfere | Fixed | ≤ 1 mm³ | 0 mm³ | Measured on the model | met |
| A-04 | Stroke at least 150 mm | Fixed | ≥ 150 mm | 200 mm | Measured on the model | met |
| A-05 | The carriage travels the full stroke without hitting anything | Fixed | ≤ 1 mm³ | 0 mm³ | Motion simulation | met |
| A-06 | Coupling bores match motor shaft and lead screw | Fixed | ≤ 0.05 mm | 0 mm | Measured on the model | met |
| A-07 | Motor shaft and lead screw sit at least 8 mm deep in the coupling | Minimum | ≥ 8 mm | 11.8 mm | Measured on the model | met |
| A-08 | The motor has reserve: usable torque at least 1.2 times the requirement | Fixed | ≥ 1.2 | 2.13 | Calculated | met |
| A-09 | The lead screw stays below 80 % of its critical speed | Minimum | ≥ 1 | 10.4 | Calculated | met |
| A-10 | Guide shafts bend at most 0.5 mm under load | Minimum | ≤ 0.5 mm | 0.343 mm | Calculated | met |
| A-11 | Linear bearings with a static safety of at least 3 | Minimum | ≥ 3 | 21.3 | Calculated | met |
| A-12 | Nut bracket with safety against yielding of at least 3 | Minimum | ≥ 3 | 11.8 | FEM | met |
| A-13 | Nut bracket gives way by at most 0.1 mm under feed | Wish | ≤ 0.1 mm | 0.0188 mm | FEM | met |
| A-14 | Nut bracket can be bent | Fixed | ≤ 0 | 0 | Measured on the model | met |
| A-15 | Motor, bearings and nut stay at least 1 mm above the base plate | Fixed | ≥ 1 mm | 3 mm | Measured on the model | met |
| A-16 | Total mass without load at most 5 kg | Wish | ≤ 5 kg | 3.49 kg | Measured on the model | met |

In addition, 6 main dimensions and quantities between the subassemblies are checked. All results are in [measurement.json](output/measurement.json).

The code was also built with 19 other sets of dimensions. 19 of them gave a valid model.

## Drawings

**Drawing sheet of the assembly** [PDF](output/drawing.pdf)

![Drawing sheet of the assembly](output/drawing.png)

**Part sheet: Nut bracket** [PDF](output/drawing_K05.pdf)

![Part sheet: Nut bracket](output/drawing_K05.png)

**Flat pattern: Nut bracket** [PDF](output/flat_pattern_K05.pdf) [DXF](output/flat_pattern_K05_laser.dxf)

![Flat pattern: Nut bracket](output/flat_pattern_K05.png)

## Simulation

**Nut bracket under feed force**: highest stress 19.9 MPa, deformation 0.0188 mm, safety 11.8.

Support fully fixed to the carriage, force even under the nut flange. Yield strength 235 MPa for S235JR.

![Nut bracket under feed force](output/fem_holder.png)

**Motion in MuJoCo**

- Carriage over the full stroke. 8 N of thrust and 40 Ns/m of damping instead of the lead screw, first to the motor side, then to the other end position. Only the travel is checked.

## Bill of materials

| Item | Qty | Name | Material | Mass in kg |
|---|---|---|---|---|
| 1 | 1 | Base plate | EN AW-5754 | 1.42 |
| 2 | 1 | Motor plate | EN AW-5754 | 0.0627 |
| 3 | 2 | Bearing plate | EN AW-5754 | 0.388 |
| 4 | 1 | Carriage plate | EN AW-5754 | 0.393 |
| 5 | 1 | Nut bracket | S235JR | 0.0461 |
| 6 | 2 | Guide shaft 8 h6, cut | Cf53, hardened | 0.276 |
| 7 | 1 | Trapezoidal lead screw Tr8×8, cut | 1.4301 | 0.162 |
| 8 | 1 | Stepper motor | Mixed | 0.39 |
| 9 | 1 | Coupling | Aluminium | 0.018 |
| 10 | 2 | Flange bearing | Die-cast zinc, steel | 0.0731 |
| 11 | 4 | Shaft support | Aluminium | 0.052 |
| 12 | 4 | Linear bearing | Aluminium, steel | 0.2 |
| 13 | 1 | Flange nut | Brass | 0.0116 |

## Parameters

These dimensions can be changed in the configurator without a language model.

| Parameter | Value | From | To |
|---|---|---|---|
| Stroke | 200 mm | 150 | 400 |
| Length of the carriage | 120 mm | 100 | 200 |
| Distance of the guide shafts | 90 mm | 80 | 160 |
| Thickness of the plates | 10 mm | 8 | 10 |
| Load on the carriage | 3 kg | 0 | 6 |
| Feed force | 60 N | 0 | 200 |
| Position of the carriage | 30 % | 0 | 100 |

## Assumptions and limits

- Claude chose the product and the purchased parts for this example, the only specification was that uploaded components are installed
- Axis lies horizontally, 3 kg load, 60 N feed, 50 mm/s, 1 m/s²
- At 50 mm/s half the holding torque is still usable, no torque curve was available
- Thread friction 0.2 (steel on brass, dry), rolling friction 0.01
- Nut bracket of S235JR with 235 MPa yield strength, in aluminium it would be below safety 3 at 150 N feed
- Bolt circle and flange of the nut, mounting dimensions of the NEMA 23 motor and outer dimensions of the 6.35 to 8 mm coupling are common dimensions without a data sheet
- Machine park contains sample values
- The STEP models of the purchased parts are simplified and built from data sheet dimensions. Upload the manufacturer's files before production.
- Swapping to the NEMA 23 motor also needs the 6.35 to 8 mm coupling. Without it A-06 reports the error.
- The manufacturer gives no permissible torque for the coupling.
- No load ratings are available for the flange bearing, so the bearing force is not verified.
- Limit switches, cover of the lead screw and cable routing are missing. There is a crushing hazard between carriage and bearing plate.

## Files

| File | Content |
|---|---|
| [output/model.step](output/model.step) | 3D model for any CAD program |
| [output/drawing.pdf](output/drawing.pdf) | Drawing |
| [output/bom.csv](output/bom.csv) | Bill of materials |
| [output/specification.md](output/specification.md) | Specification sheet with all results |
| [model.py](model.py) | Parametric code of the model |
| [spec.json](spec.json) | Specification |
| [analysis.md](analysis.md) | Analysis: functions, variants, calculations |
| [parts](parts) | Purchased parts with data |
| [knowledge](knowledge) | Expert knowledge for the agents |

STL, part files and the other sheets are created by the app when it builds the example.
