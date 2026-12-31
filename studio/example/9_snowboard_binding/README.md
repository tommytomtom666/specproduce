# Snowboard binding

**Change by specification**

![Two snowboard bindings side by side, the right one with cut-outs in the foot holder](../../../docs/images/samples/snowboard_binding.jpg)

The binding was finished when the wish came up to make it lighter. No slider could do that. The change was therefore first written as a specification, with proposal, design, tasks and tests, and only built after approval. The cut-outs are now an option in the configurator.

> This is a demo of the change workflow, not a tested sports device. The AI answers, including the ones to the questions, were written in advance. Building, measuring and FEM ran for real.

[Turn the model in 3D on the website](https://tommytomtom666.github.io/specproduce/examples/snowboard-binding/) · [All examples](../README.md)

## Task

> Snowboard strap binding for boards with the 4 x 4 screw pattern. The stance angle can be set, two straps with ratchets hold instep and toes, a highback supports the lower leg.

| Size | Mass | Pieces | Requirements met |
|---|---|---|---|
| 297 × 145 × 288 mm | 0.935 kg | 23 | 11 of 13 |

## How the change was made

The wish was: The foot holder should get cut-outs in the side walls so that it becomes lighter. It should be an option in the configurator.

The change is a folder of its own, following the idea of OpenSpec. It says why, what changes and what does not. New requirements bring their tests with them. After approval they became part of the specification.

| Step | Result |
|---|---|
| Proposal | Pockets in both side walls with slanted webs, two windows in the sole plate. Highback and heel hoop stay as they are. |
| Specification | Three new parameters and requirement A-13 with three scenarios: webs of at least 8 mm, at least 25 % less mass, no collisions. |
| Approval | The specification only counts after Accept. |
| New version | All old and new checks run. With cut-outs the foot holder is 34 % lighter, 159 g. The option is off by default, so existing sizes stay the same. |

[Read the proposal](changes/1_cut_outs_in_the_foot_holder/proposal.md)

[Read the design](changes/1_cut_outs_in_the_foot_holder/design.md)

[Changes to the specification with all scenarios](changes/1_cut_outs_in_the_foot_holder/delta.yaml)

## Requirements and results

SpecProduce checks everything that can be measured or calculated, and does so again for each new version.

| No. | Requirement | Kind | Target | Actual | Check | Result |
|---|---|---|---|---|---|---|
| A-01 | Fits boards with the 4 x 4 screw pattern | Fixed | = 40 mm | 40 mm | Measured on the model | met |
| A-02 | Stance angle can be set on the disc | Fixed | = 15 ° | 15 ° | Measured on the model | met |
| A-03 | Two straps hold instep and toes, a highback supports the lower leg | Fixed | – | – | Checked by eye | check by eye |
| A-04 | No interference between the parts | Fixed | ≤ 1 mm³ | 0 mm³ | Measured on the model | met |
| A-05 | The whole binding is light | Wish | ≤ 1.2 kg | 0.935 kg | Measured on the model | met |
| A-06 | The disc clamps the foot holder and does not rest on the board | Fixed | ≥ 0.3 mm | 0.5 mm | Measured on the model | met |
| A-07 | Boots up to 108 mm wide fit between the side walls | Fixed | ≥ 108 | 112 | Measured on the model | met |
| A-08 | Foot holder withstands the pull of the ankle strap | Fixed | ≥ 2.5 | 17.2 | FEM | met |
| A-09 | Foot holder stays stiff so that steering is direct | Fixed | ≤ 1.5 mm | 0.449 mm | FEM | met |
| A-10 | Highback reaches the calf | Fixed | ≥ 240 mm | 280 mm | Measured on the model | met |
| A-11 | The boot fits under the open ankle strap | Fixed | ≥ 110 mm | 125.2 mm | Measured on the model | met |
| A-12 | Ratchets hold and open at -20 °C with gloves | Fixed | – | – | Trial on the real part | trial needed |
| A-13 | With cut-outs the foot holder is clearly lighter and keeps webs that can be moulded | Fixed | 3 scenarios | 3 met | Scenarios | met |

In addition, 5 main dimensions and quantities between the subassemblies are checked. All results are in [measurement.json](output/measurement.json).

The code was also built with 27 other sets of dimensions. 27 of them gave a valid model.

## Drawings

**Drawing sheet of the assembly** [PDF](output/drawing.pdf)

![Drawing sheet of the assembly](output/drawing.png)

## Simulation

**Foot holder under strap pull**: highest stress 5.22 MPa, numerical peak at support or load edge 17.8 MPa, deformation 0.449 mm, safety 17.2.

Clamped on the seat of the disc, ankle strap 500 N upwards on each side, highback 500 N backwards through the hoop screws. PA6 GF30 conditioned, short-term, without notch effect of the fibres

![Foot holder under strap pull](output/fem_holder.png)

## Bill of materials

| Item | Qty | Name | Material | Mass in kg |
|---|---|---|---|---|
| 1 | 1 | Disc | PA6 GF30 | 0.053 |
| 2 | 4 | Disc screw M6 x 12 | A2-70 | 0.0214 |
| 3 | 1 | Foot holder | PA6 GF30 | 0.47 |
| 4 | 1 | Heel hoop | EN AW-6061 T6 | 0.0902 |
| 5 | 4 | Hoop screw M6 | A2-70 | 0.0205 |
| 6 | 1 | Footbed | EVA | 0.0176 |
| 7 | 1 | Highback | PA12 | 0.102 |
| 8 | 2 | Highback screw M6 | A2-70 | 0.0096 |
| 9 | 1 | Ankle strap | TPU | 0.061 |
| 10 | 1 | Toe strap | TPU | 0.037 |
| 11 | 4 | Strap screw M6 | A2-70 | 0.0197 |
| 12 | 2 | Ratchet | EN AW-6061 T6 | 0.0333 |

## Parameters

These dimensions can be changed in the configurator without a language model.

| Parameter | Value | From | To |
|---|---|---|---|
| Length of the foot holder | 230 mm | 215 | 270 |
| Clear width for the boot | 112 mm | 104 | 130 |
| Height of the side walls at the heel | 88 mm | 76 | 105 |
| Thickness of the side walls | 6 mm | 5 | 8 |
| Height of the highback above the walls | 190 mm | 150 | 230 |
| Forward lean of the highback | 12 ° | 0 | 25 |
| Stance angle on the board | 15 ° | -30 | 30 |
| Design force of the ankle strap per side | 500 N | 300 | 800 |
| Cut-outs in the foot holder | 0 | 0 | 1 |
| Cut-outs per side wall | 4 | 2 | 5 |
| Width of the webs between the cut-outs | 9 mm | 8 | 14 |

## Assumptions and limits

- Boot width 108 mm, that is about EU 42 to 44.
- Design force of the ankle strap 500 N per side, highback 500 N in total. No values for falls and jumps.
- PA6 GF30 conditioned: E = 6000 N/mm², strength 90 N/mm².
- The mounting disc fits the 4 x 4 pattern only. Channel and 3D pattern need another disc.
- Cut-outs: webs of 9 mm. Snow may get in from the side, the footbed lies above the windows.
- This is a demonstration of the app, not a tested sports device. A binding needs load tests, also in the cold.
- Teeth between disc and foot holder, ratchet mechanism and padding of the straps are not modelled.
- Strength with cut-outs is only proven once a version with cut-outs is built, because FEM runs with the chosen dimensions.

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
| [changes](changes) | Accepted changes with proposal and tasks |

STL, part files and the other sheets are created by the app when it builds the example.
