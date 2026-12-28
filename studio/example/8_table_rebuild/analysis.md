# Table from STEP and DXF

## Task

A finished table design is to become adjustable. There is one STEP file and five drawings as DXF, nothing else. The design stays as it is. What is wanted are the dimensions that drive and the relations that all others follow.

## What the files contain

15 bodies, 6 different parts: top, two sides, web, strut, eight turns of top lashing, two cross ropes. All dimensions of the drawings occur on the model. Material and mass are in the title blocks, loads are nowhere.

## Requirements

{{requirements}}

## Solution variants

Three ways to make the table adjustable: every dimension individually, scale everything, or a few main dimensions with formulas for the rest.

## Evaluation

{{evaluation}}

Scaling is ruled out because there is no 22.8 mm thick chipboard to buy. Individual dimensions let slot and panel drift apart.

## System design

Origin at the table centre on the floor, X lengthwise, Y across, Z upwards, as in the STEP file.

{{subassemblies}}

## Relations

| Dimension | Formula | Original |
|---|---|---|
| Outside of the side from the centre | length / 2 − overhang | 460 mm |
| Height of the side | height − panel thickness | 721 mm |
| Slot | panel thickness + 1 | 20 mm |
| Width of the rope notch | rope + 3 | 13 mm |
| Depth of the rope notch | 2 × rope + 15 | 35 mm |
| Slot in the web | web height / 2 | 100 mm |
| Slot in the strut | strut depth / 2 | 50 mm |
| Length of the web | 2 × (outside + 70) | 1060 mm |
| Length of the strut | 2 × (outside + 50) | 1020 mm |
| Upper cross notches | side height − 186 ± 46.5 | 488.5 and 581.5 mm |

The formulas match the original. That they are meant the same way at other dimensions is an assumption.

## Added after the rebuild

The original knows only one size. For larger and lower tables two things were added, both are switched off for the original:

- A centre support in the table centre. It is set back far enough for the ropes to pass freely.
- A second rope cross on the other long side.

When they are needed is defined in the rulebook of the project. The limits there are assumptions.

## Parameter

{{parameter}}

## Assumptions and open points

- Loads are missing in the files. They have to be added for a verification of the load capacity.
- Chipboard is only available in fixed thicknesses. The configurator therefore offers 16, 19, 22 and 25 mm.
