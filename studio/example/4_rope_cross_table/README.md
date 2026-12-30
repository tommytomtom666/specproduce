# Rope cross table

**Cutting plan and drawings**

![Table with its panels laid out as in the cutting plan](../../../docs/images/samples/rope_cross_table.jpg)

A table made of pressed wood panels and a climbing rope, without screws and glue, for someone who only has a saw. The app places all panels on one raw board of 2500 × 1250 mm and draws a sheet for every part.

[Turn the model in 3D on the website](https://tommytomtom666.github.io/specproduce/examples/rope-cross-table/) · [All examples](../README.md)

## Task

> Table made of pressed wood panels and a climbing rope. The only tool is a saw.

| Size | Mass | Pieces | Requirements met |
|---|---|---|---|
| 1200 × 640 × 750 mm | 24.7 kg | 15 | 10 of 12 |

## From the model to the saw

The cutting plan leaves 3 mm for every saw cut and is available as PDF and DXF. Each part also has its own sheet with all notches and slots. The side panel is shown below as an example.

One wish was not met. With 50 kg on the middle of the long edge the top gives way by 6.8 mm instead of 5 mm. SpecProduce shows this openly, since wishes do not stop a design.

## Requirements and results

SpecProduce checks everything that can be measured or calculated, and does so again for each new version.

| No. | Requirement | Kind | Target | Actual | Check | Result |
|---|---|---|---|---|---|---|
| A-01 | Only pressed panels and climbing rope, no screws, no glue | Fixed | – | – | Checked by eye | check by eye |
| A-02 | Only saw cuts from the panel edge, no drilling and no cut-out within the surface | Fixed | = 0 | 0 | Measured on the model | met |
| A-03 | Parts do not interfere | Fixed | ≤ 1 mm³ | 0 mm³ | Measured on the model | met |
| A-04 | Does not tip when 75 kg sit on the table end | Minimum | ≥ 75 kg | 79.5 kg | Calculated | met |
| A-05 | 50 kg on the long edge: safety against fracture at least 2 | Minimum | ≥ 2 | 3.36 | FEM | met |
| A-06 | 50 kg on the long edge: at most 5 mm deformation | Wish | ≤ 5 mm | 6.85 mm | FEM | wish not met |
| A-07 | Ropes visibly stabilise the table: crosses alone hold 100 N lengthwise with at most 15 mm of travel | Fixed | ≤ 15 mm | 13 mm | Calculated | met |
| A-08 | Every part fits on the raw panel | Fixed | = 0 | 0 | Measured on the model | met |
| A-09 | Legroom between the sides at least 600 mm | Wish | ≥ 600 mm | 882 mm | Measured on the model | met |
| A-10 | Everything from one raw panel | Wish | ≤ 1 | 1 | Measured on the model | met |
| A-11 | At most 20 m of rope | Wish | ≤ 20 m | 13.3 m | Measured on the model | met |
| A-12 | The rope protrudes at most 13 mm above the table surface | Wish | ≤ 13 mm | 10.5 mm | Measured on the model | met |

In addition, 5 main dimensions and quantities between the subassemblies are checked. All results are in [measurement.json](output/measurement.json).

The code was also built with 35 other sets of dimensions. 35 of them gave a valid model.

## Drawings

**Drawing sheet of the assembly** [PDF](output/drawing.pdf)

![Drawing sheet of the assembly](output/drawing.png)

**Section with dimensions** [PDF](output/drawing_section.pdf)

![Section with dimensions](output/drawing_section.png)

**Cutting plan for the raw panel** [PDF](output/cutting_plan.pdf) [DXF](output/cutting_plan.dxf)

![Cutting plan for the raw panel](output/cutting_plan.png)

**Part sheet: Side** [PDF](output/drawing_K02.pdf) [DXF](output/laser_K02.dxf)

![Part sheet: Side](output/drawing_K02.png)

## Simulation

**50 kg on the middle of the long edge**: highest stress 3.27 MPa, deformation 6.85 mm, safety 3.36.

Top, sides, web and strut count as firmly connected, the ropes are missing. In reality the loosely resting top gives way a little more. Instead of the yield strength, the bending strength of P2 chipboard counts.

![50 kg on the middle of the long edge](output/fem_edge.png)

## Bill of materials

| Item | Qty | Name | Material | Mass in kg |
|---|---|---|---|---|
| 1 | 1 | Table top | Chipboard P2 | 9.44 |
| 2 | 2 | Side | Chipboard P2 | 10.9 |
| 3 | 1 | Web | Chipboard P2 | 2.57 |
| 4 | 1 | Strut | Chipboard P2 | 1.24 |
| 5 | 8 | Top lashing, turn | Climbing rope polyamide | 0.198 |
| 6 | 2 | Cross rope | Climbing rope polyamide | 0.317 |

## Parameters

These dimensions can be changed in the configurator without a language model.

| Parameter | Value | From | To |
|---|---|---|---|
| Table length | 1,200 mm | 800 | 1,800 |
| Table width | 640 mm | 500 | 900 |
| Table height | 740 mm | 450 | 1,100 |
| Panel thickness | 19 mm | 16 | 28 |
| Overhang of the top beyond the side | 140 mm | 80 | 250 |
| Height of the web | 200 mm | 160 | 300 |
| Web protrudes beyond the side | 70 mm | 50 | 75 |
| Clearance in the slot | 1 mm | 0.5 | 1.5 |
| Rope diameter | 10 mm | 8 | 12 |
| Rope crosses: 1 back only, 2 front and back | 1 | 1 | 2 |
| Turns per corner | 2 | 1 | 3 |
| Distance between the two rope notches | 80 mm | 60 | 120 |
| Rope notch of the side below the top | 90 mm | 60 | 120 |
| Raw panel length | 2,500 mm | 1,500 | 2,800 |
| Raw panel width | 1,250 mm | 600 | 2,070 |

## Assumptions and limits

- Table size 1200 x 640 x 740 mm. 640 mm width so that all parts come from one raw panel
- Raw panel 2500 x 1250 x 19 mm, chipboard P2 with 650 kg/m³
- Bending strength 11 MPa and modulus of elasticity 1600 MPa for 13 to 20 mm, thicker panels correspondingly less, from a Kronospan data sheet for P2 chipboard. The grade of the panel at hand is unknown
- Rope 10 mm in diameter, density estimated at 900 kg/m³
- The saw is a jigsaw with a kerf of about 3 mm. A handsaw also works, then chisel out the bottom of the notch or saw it away in several cuts
- 1 m of rope per piece for knots and tensioning loop
- Rope stretches by 10 % at 80 kg, the maximum for single ropes to EN 892. Old ropes differ
- One cross sits at the back so that there is room for the legs at the front
- Loads: 50 kg on the edge, 75 kg at the table end
- A climbing rope that has been cut up must never be used for climbing again. Only use a retired rope.
- Dynamic climbing rope stretches. If it goes slack, the table wobbles. Retension after a few days.
- Pressed board swells when wet: use indoors only, seal cut edges with wax or varnish.
- Wear a dust mask and safety glasses when sawing.
- Knots and rope ends are not modelled.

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

STL, part files and the other sheets are created by the app when it builds the example.
