# Table from STEP and DXF

**Finished models become parametric**

![Line drawing of the uploaded table next to a smaller rebuilt table](../../../docs/images/samples/table_rebuild.jpg)

The starting point was a STEP file with five DXF drawings, without any code. The app measured both, the table was rebuilt as parametric code, and the result was compared with the original body by body. Afterwards length, width, height and more can be changed.

[Turn the model in 3D on the website](https://tommytomtom666.github.io/specproduce/examples/table-rebuild/) · [All examples](../README.md)

## Task

> Take over the rope cross table from STEP and DXF. Length, width, height, overhang, panel thickness and rope should be adjustable.

| Size | Mass | Pieces | Requirements met |
|---|---|---|---|
| 1200 × 640 × 750 mm | 24.7 kg | 15 | 12 of 13 |

## Compared with the original

Before the code may be changed, it has to prove itself. Built with the dimensions of the upload, all 15 bodies match the STEP file in shape and position within the limit of 0.1 mm. The measured deviation is 0 mm.

These sizes are stored as presets in the configurator. Only the first was in the uploaded files.

| Preset | Length | Width | Height |
|---|---|---|---|
| Original | 1200 mm | 640 mm | 740 mm |
| Desk | 1400 mm | 700 mm | 740 mm |
| Dining table | 1900 mm | 850 mm | 740 mm |
| Coffee table | 1000 mm | 600 mm | 450 mm |

[The uploaded files](original)

[How dimensions became formulas](analysis.md)

## Requirements and results

SpecProduce checks everything that can be measured or calculated, and does so again for each new version.

| No. | Requirement | Kind | Target | Actual | Check | Result |
|---|---|---|---|---|---|---|
| A1 | All parts fit into each other without collision | Fixed | ≤ 1 mm³ | 0 mm³ | Measured on the model | met |
| A2 | Top edge of the table top at most 800 mm | Fixed | ≤ 800 mm | 740 mm | Measured on the model | met |
| A3 | Legroom under the web at least 200 mm | Minimum | ≥ 200 mm | 521 mm | Measured on the model | met |
| A4 | The rope stays below 20 m | Wish | ≤ 20 m | 7.28 m | Measured on the model | met |
| A5 | Sides stand far enough apart for a chair to fit in between | Minimum | ≥ 400 mm | 882 mm | Measured on the model | met |
| A6 | Ropes lie in their notches and do not float | Fixed | – | – | Checked by eye | check by eye |
| O-0 | Same number of bodies as in the original (15) | Fixed | – | – | Measured on the model | met |
| O-K01 | Table top: shape and position as in the original | Fixed | ≤ 0.1 mm | 0 mm | Measured on the model | met |
| O-K02 | Side: shape and position as in the original | Fixed | ≤ 0.1 mm | 0 mm | Measured on the model | met |
| O-K03 | Web: shape and position as in the original | Fixed | ≤ 0.1 mm | 0 mm | Measured on the model | met |
| O-K04 | Strut: shape and position as in the original | Fixed | ≤ 0.1 mm | 0 mm | Measured on the model | met |
| O-K05 | Top lashing, turn: shape and position as in the original | Fixed | ≤ 0.1 mm | 0 mm | Measured on the model | met |
| O-K06 | Cross rope: shape and position as in the original | Fixed | ≤ 0.1 mm | 0 mm | Measured on the model | met |

In addition, 4 main dimensions and quantities between the subassemblies are checked. All results are in [measurement.json](output/measurement.json).

The code was also built with 24 other sets of dimensions. 24 of them gave a valid model.

## Drawings

**Drawing sheet of the assembly** [PDF](output/drawing.pdf)

![Drawing sheet of the assembly](output/drawing.png)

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
| Length of the table top | 1,200 | 800 | 2,000 |
| Width of the table top | 640 | 500 | 900 |
| Table height | 740 | 450 | 800 |
| Overhang of the top beyond the side | 140 | 90 | 220 |
| Thickness of the pressed panel | 19 | 16 | 25 |
| Diameter of the rope | 10 | 8 | 14 |
| Height of the web | 200 | 140 | 260 |
| Depth of the strut | 100 | 80 | 140 |
| Support in the table centre | 0 pcs | 0 | 1 |
| Rope crosses, one or on both long sides | 1 pcs | 1 | 2 |

## Assumptions and limits

- Which dimensions drive and which grow along is not in STEP and DXF. This division was chosen.
- Slot equals panel thickness plus 1 mm, notch equals rope plus 3 mm, notch depth equals twice the rope plus 15 mm. These formulas are right for the original, at other dimensions they are assumed.
- Feet, height of the strut and position of the notches below the top edge of the sides stay the same at every size.
- Densities from the mass in the title block and the measured volume: chipboard 650, rope 900 kg/m³.
- All limits of the controls are chosen so that the model stays buildable.
- Centre support and second rope cross do not exist on the original. They were added for larger tables and are switched off for the original.
- Loads are not in STEP and DXF. The limits of the rules come from the rulebook and are assumptions.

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
| [original](original) | The uploaded STEP and DXF files |

STL, part files and the other sheets are created by the app when it builds the example.
