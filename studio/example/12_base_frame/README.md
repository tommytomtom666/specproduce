# Base frame for machines

**Plug projects together**

![Ventilation unit floating above an orange base frame with four feet, thin lines show where the two projects join](../../../docs/images/samples/base_frame.jpg)

A project of its own that other projects stand on. It has its own configurator, rulebook and checks. Through its connection it takes over length, width, supports and weight of the machine above. In the configurator of the ventilation unit it can be attached directly.

> Sheet thicknesses, loads and limits are assumptions, the levelling foot is a dummy with sample values.

[Turn the model in 3D on the website](https://tommytomtom666.github.io/specproduce/examples/base-frame/) · [All examples](../README.md)

## Task

> Base frame for machines that stand on their outer edges, such as ventilation units. Length, width and the position of the supports follow the machine. With levelling feet and holes for crane lifting.

| Size | Mass | Pieces | Requirements met |
|---|---|---|---|
| 2000 × 806 × 210 mm | 35.4 kg | 18 | 9 of 10 |

## What the connection decides

The rulebook of the frame applies to whatever stands on it. The unit does not need to know these rules, so either side can be changed or swapped.

| Ventilation unit | Weight | Feet per side | Rails |
|---|---|---|---|
| 2000 × 800 mm | 276 kg | 2 | 3 mm |
| 2600 × 1000 mm | 392 kg | 3, rule RB-01 | 4 mm, rule RB-03 |

[Connection of the frame](connections.yaml)

[Rulebook of the frame](rulebook.yaml)

[Analysis with sizing](analysis.md)

## Requirements and results

SpecProduce checks everything that can be measured or calculated, and does so again for each new version.

| No. | Requirement | Kind | Target | Actual | Check | Result |
|---|---|---|---|---|---|---|
| A-01 | The rails lie flush under the long edges, for narrow and wide machines | Fixed | 2 scenarios | 2 met | Scenarios | met |
| A-02 | No interference of the parts | Fixed | ≤ 1 mm³ | 0 mm³ | Measured on the model | met |
| A-03 | All bent parts comply with the bending rules | Fixed | ≤ 0 | 0 | Measured on the model | met |
| A-04 | Side rail during crane lifting at 2 g: safety against yielding | Fixed | ≥ 2 | 2.62 | FEM | met |
| A-05 | Each foot carries at most 2000 N, including 50 % for uneven ground | Fixed | ≤ 2,000 N | 1,104 N | Calculated | met |
| A-06 | The rail sags at most 1 mm between two feet | Fixed | ≤ 1 mm | 0.408 mm | Calculated | met |
| A-07 | The frame can also be ordered without feet, for a flat floor | Fixed | 2 scenarios | 2 met | Scenarios | met |
| A-08 | The cross members stand under the supports of the machine | Fixed | 2 scenarios | 2 met | Scenarios | met |
| A-09 | Lifting by crane is tested once with 1.25 times the load | Fixed | – | – | Trial on the real part | trial needed |
| RB-02 | Rulebook: Number of feet by weight (feet_per_side) | Fixed | ≥ 2 | 2 | Measured on the model | met |

In addition, 6 main dimensions and quantities between the subassemblies are checked. All results are in [measurement.json](output/measurement.json).

The code was also built with 17 other sets of dimensions. 17 of them gave a valid model.

## Drawings

**Drawing sheet of the assembly** [PDF](output/drawing.pdf)

![Drawing sheet of the assembly](output/drawing.png)

**Part sheet: Side rail** [PDF](output/drawing_K01.pdf)

![Part sheet: Side rail](output/drawing_K01.png)

**Flat pattern: Side rail** [PDF](output/flat_pattern_K01.pdf) [DXF](output/flat_pattern_K01_laser.dxf)

![Flat pattern: Side rail](output/flat_pattern_K01.png)

## Simulation

**Side rail during crane lifting at 2 g**: highest stress 89.8 MPa, numerical peak at support or load edge 204 MPa, deformation 1.57 mm, safety 2.62.

300 kg spread evenly over both rails, two tubes through the holes

![Side rail during crane lifting at 2 g](output/fem_rail.png)

## Bill of materials

| Item | Qty | Name | Material | Mass in kg |
|---|---|---|---|---|
| 1 | 2 | Side rail | S235JR, galvanised | 19.7 |
| 2 | 2 | End cross member | S235JR, galvanised | 6.83 |
| 3 | 2 | Cross member under support | S235JR, galvanised | 6.83 |
| 4 | 4 | Sealing tape | EPDM | 0.986 |
| 5 | 4 | Lug | S235JR, galvanised | 0.396 |
| 6 | 4 | Levelling foot | Mixed | 0.72 |

## Parameters

These dimensions can be changed in the configurator without a language model.

| Parameter | Value | From | To |
|---|---|---|---|
| Length of the machine | 2,000 mm | 1,500 | 3,000 |
| Width of the machine | 800 mm | 700 | 1,200 |
| Height of the frame without feet | 120 mm | 100 | 200 |
| First support of the machine from the front end | 620 mm | 500 | 1,400 |
| Second support of the machine from the front end | 1,180 mm | 900 | 2,200 |
| Weight of the machine | 300 kg | 100 | 1,000 |
| Sheet thickness of the rails | 3 mm | 3 | 6 |
| Levelling feet | 1 | 0 | 1 |
| Feet per side | 2 | 2 | 4 |

## Assumptions and limits

- Flat floor or even supports under the feet.
- The machine spreads its weight evenly over both rails.
- Lifting with two tubes and a spreader, 2 g for jerks.
- All sheet thicknesses and limits are general guide values.
- Not included: screws between machine and lugs, lifting tubes, earthing.
- Welds are not calculated. The safety factor of 2 is meant to cover them, a welding engineer has to confirm it.
- Foot and tape are placeholders in common sizes.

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
| [rulebook.yaml](rulebook.yaml) | Rulebook |
| [parts](parts) | Purchased parts with data |

STL, part files and the other sheets are created by the app when it builds the example.
