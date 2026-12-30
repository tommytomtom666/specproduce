# Mounting bracket

**New dimensions without AI**

![Three mounting brackets in different sizes](../../../docs/images/samples/mounting_bracket.jpg)

The smallest example, a single bent part. It shows that a design in SpecProduce is parametric code. The three brackets in the picture come from the same file, only the dimensions differ. The configurator needs a few seconds for a new size, no language model and no API key.

[Turn the model in 3D on the website](https://tommytomtom666.github.io/specproduce/examples/mounting-bracket/) · [All examples](../README.md)

## Task

> Mounting bracket made of sheet steel, 80 mm wide, 60 mm deep, 40 mm high, with four holes for M6.

| Size | Mass | Pieces | Requirements met |
|---|---|---|---|
| 80 × 60 × 40 mm | 0.229 kg | 1 | 6 of 7 |

## One code

These are the three sizes in the picture. Every size runs through the same checks before it becomes a version.

| Bracket | Width | Depth | Height | Hole spacing |
|---|---|---|---|---|
| As ordered | 80 mm | 60 mm | 40 mm | 50 mm |
| Large | 130 mm | 60 mm | 75 mm | 50 mm |
| Deep | 70 mm | 90 mm | 50 mm | 40 mm |

## Requirements and results

SpecProduce checks everything that can be measured or calculated, and does so again for each new version.

| No. | Requirement | Kind | Target | Actual | Check | Result |
|---|---|---|---|---|---|---|
| A-01 | Width 80 mm | Fixed | = 80 mm | 80 mm | Measured on the model | met |
| A-02 | Base leg 60 mm deep | Fixed | = 60 mm | 60 mm | Measured on the model | met |
| A-03 | Wall leg 40 mm high | Fixed | = 40 mm | 40 mm | Measured on the model | met |
| A-04 | Four through holes for M6 | Fixed | = 4 | 4 | Measured on the model | met |
| A-05 | Edge distance at least 1.5 times the hole diameter | Minimum | ≥ 1.5 | 1.77 | Measured on the model | met |
| A-06 | Mass at most 0.30 kg | Wish | ≤ 0.3 kg | 0.229 kg | Measured on the model | met |
| A-07 | Carries 100 N on the base leg, lever arm 47 mm | Fixed | – | – | Trial on the real part | trial needed |

The code was also built with 20 other sets of dimensions. 20 of them gave a valid model.

## Drawings

**Drawing sheet** [PDF](output/drawing.pdf)

![Drawing sheet](output/drawing.png)

## Parameters

These dimensions can be changed in the configurator without a language model.

| Parameter | Value | From | To |
|---|---|---|---|
| Width in X | 80 mm | 70 | 160 |
| Depth of the base leg in Y | 60 mm | 45 | 120 |
| Height of the wall leg in Z | 40 mm | 40 | 120 |
| Sheet thickness | 4 mm | 2 | 5 |
| Through hole | 6.6 mm | 4.5 | 9 |
| Spacing of the holes in X | 50 mm | 25 | 50 |
| Hole centre to end of leg | 13 mm | 10 | 15 |
| Radius of the free corners | 6 mm | 1 | 8 |

## Assumptions and limits

- Load 100 N static, introduced through two screws per leg
- Dry indoor space
- Permissible bending stress 235 / 1.5 = 157 MPa
- The flat pattern is not part of the drawing.

## Files

| File | Content |
|---|---|
| [output/model.step](output/model.step) | 3D model for any CAD program |
| [output/drawing.pdf](output/drawing.pdf) | Drawing |
| [output/specification.md](output/specification.md) | Specification sheet with all results |
| [model.py](model.py) | Parametric code of the model |
| [spec.json](spec.json) | Specification |
| [analysis.md](analysis.md) | Analysis: functions, variants, calculations |

STL, part files and the other sheets are created by the app when it builds the example.
