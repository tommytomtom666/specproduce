# Weather roof for machines

**A cut-out where the machine needs it**

![Flat roof with a rain hood over its opening, floating above a ventilation unit](../../../docs/images/samples/unit_roof.jpg)

A project of its own that lies on other projects. The machine gives length, width and the place of its air intake. The roof makes the cut-out with upstand, sleeve and rain hood, and tells the machine its weight. In the configurator of the ventilation unit it can be attached directly.

> Snow load, wind and limits are assumptions. This is no proof of stability for a certain place.

[Turn the model in 3D on the website](https://tommytomtom666.github.io/specproduce/examples/unit-roof/) · [All examples](../README.md)

## Task

> Flat weather roof for machines that stand outdoors, such as ventilation units. Length, width and the position of an opening follow the machine. The opening lets an air duct or an intake through, with upstand and rain hood.

| Size | Mass | Pieces | Requirements met |
|---|---|---|---|
| 2200 × 1001 × 296 mm | 69.8 kg | 14 | 14 of 15 |

## What the rulebook decides

The roof applies its own rules to whatever carries it.

| When | Then |
|---|---|
| Machine wider than 1050 mm | Four rails instead of three, rule RB-01 |
| Snow load above 2 kN/m² | At most 440 mm between two rails, rule RB-02 |
| Machine with intake on top | The opening ends 280 mm before the end of the machine, rule RB-04 |

[Connection of the roof](connections.yaml)

[Rulebook of the roof](rulebook.yaml)

[Analysis with sizing](analysis.md)

## Requirements and results

SpecProduce checks everything that can be measured or calculated, and does so again for each new version.

| No. | Requirement | Kind | Target | Actual | Check | Result |
|---|---|---|---|---|---|---|
| A-01 | The roof covers the whole machine with an overhang, for short and long, narrow and wide machines | Fixed | 2 scenarios | 2 met | Scenarios | met |
| A-02 | The roof has an opening for an air duct whose position the machine gives | Fixed | 2 scenarios | 2 met | Scenarios | met |
| A-03 | No rain gets in through the opening: upstand above the roof | Fixed | ≥ 80 mm | 90 mm | Measured on the model | met |
| A-04 | The skirt of the hood reaches below the rim of the sleeve | Fixed | ≥ 25 mm | 28 mm | Measured on the model | met |
| A-05 | The roof drains to the rear and air passes below it | Fixed | 1 scenarios | 1 met | Scenarios | met |
| A-06 | The roof sheet does not yield under snow | Fixed | ≥ 1.5 | 3.54 | Calculated | met |
| A-07 | The roof sheet sags at most 5 mm under snow | Fixed | ≤ 5 mm | 1.15 mm | Calculated | met |
| A-08 | Wind pulls with at most 500 N on every screw | Fixed | ≤ 500 N | 112.1 N | Calculated | met |
| A-09 | Parts do not interfere | Fixed | ≤ 1 mm³ | 0 mm³ | Measured on the model | met |
| A-10 | All bent parts comply with the bending rules | Fixed | ≤ 0 | 0 | Measured on the model | met |
| A-11 | The roof is tight at joints, screws and opening | Fixed | – | – | Trial on the real part | trial needed |
| RB-01 | Rulebook: Number of rails by width (rails) | Fixed | ≥ 3 | 3 | Measured on the model | met |
| RB-04 | Rulebook: Opening clear of the rear end (opening_x) | Fixed | ≤ 1,330 | 110 | Measured on the model | met |
| RB-05 | Rulebook: Opening clear of the outer rails (opening_width) | Fixed | ≤ 618 | 596 | Measured on the model | met |
| RB-06 | Rulebook: Overhang that still fits on the sheet (overhang) | Fixed | ≤ 300 | 100 | Measured on the model | met |

In addition, 6 main dimensions and quantities between the subassemblies are checked. All results are in [measurement.json](output/measurement.json).

The code was also built with 24 other sets of dimensions. 24 of them gave a valid model.

## Drawings

**Drawing sheet of the assembly** [PDF](output/drawing.pdf)

![Drawing sheet of the assembly](output/drawing.png)

**Part sheet: Roof sheet** [PDF](output/drawing_K05.pdf)

![Part sheet: Roof sheet](output/drawing_K05.png)

**Flat pattern: Roof sheet** [PDF](output/flat_pattern_K05.pdf) [DXF](output/flat_pattern_K05_laser.dxf)

![Flat pattern: Roof sheet](output/flat_pattern_K05.png)

## Bill of materials

| Item | Qty | Name | Material | Mass in kg |
|---|---|---|---|---|
| 1 | 1 | Front rail | DX51D+Z275 | 3.87 |
| 2 | 1 | Middle rail | DX51D+Z275 | 2.5 |
| 3 | 1 | Rear rail | DX51D+Z275 | 3.06 |
| 4 | 3 | Rail seal | EPDM | 0.684 |
| 5 | 1 | Roof sheet | DX51D+Z275 | 34.3 |
| 6 | 1 | Upstand | DX51D+Z275 | 4.6 |
| 7 | 1 | Sleeve | DX51D+Z275 | 4.09 |
| 8 | 1 | Rain hood | DX51D+Z275 | 16 |
| 9 | 4 | Hood bracket | DX51D+Z275 | 0.804 |

## Parameters

These dimensions can be changed in the configurator without a language model.

| Parameter | Value | From | To |
|---|---|---|---|
| Length of the machine | 2,000 mm | 1,500 | 3,000 |
| Width of the machine | 800 mm | 700 | 1,200 |
| Overhang on all sides | 100 mm | 60 | 200 |
| Slope, falls to the rear | 2 ° | 1.5 | 5 |
| Snow load | 1.5 kN/m² | 0.5 | 3 |
| Number of rails | 3 | 3 | 4 |
| Opening for an air duct | 1 | 0 | 1 |
| Front end to the opening | 110 mm | 80 | 2,000 |
| Front side to the opening | 102 mm | 80 | 320 |
| Clear length of the opening | 390 mm | 250 | 700 |
| Clear width of the opening | 596 mm | 300 | 900 |

## Assumptions and limits

- The machine carries the roof on its outer edges and can take the middle rails on its top.
- Snow 1.5 kN/m² as a default, wind 0.8 kN/m² with a factor of 1.4 for suction and pressure from below. Both depend on the place of installation.
- The machine has a collar of 60 mm height and 1.5 mm sheet around its own opening, if it wants one.
- All limits are general guide values.
- Not included: screws, sealing tape, bird screen and damper in the opening, side walls.
- The top of the hood is drawn level, cross-break it slightly in production.
- No proof of stability for a certain place.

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

STL, part files and the other sheets are created by the app when it builds the example.
