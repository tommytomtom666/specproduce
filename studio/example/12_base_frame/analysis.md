## Task

A ventilation unit brings its own base frame along, and the next machine needs a similar one again. **Goal:** Develop a base frame as a project of its own that other projects can stand on. Length, width, supports and weight come from the machine through a connection. What follows from them for feet and sheet thickness is in the rulebook of the frame, so the machine does not need to know it.

## Requirements

| No. | Requirement | Target | Type | Source |
|---|---|---|---|---|
| A-01 | The rails lie flush under the long edges, for narrow and wide machines | met | F | User |
| A-02 | Parts do not interfere | ≤ 1 mm³ | F | Methodology |
| A-03 | All bent parts comply with the bending rules | 0 violations | F | Methodology |
| A-04 | Safety of the side rail against yielding while lifting at 2 g | ≥ 2 | F | Assumption |
| A-05 | Load per foot, with half as much again for uneven ground | ≤ 2000 N | F | Assumption |
| A-06 | Sag of the rail between two feet | ≤ 1 mm | M | Assumption |
| A-07 | Can also be ordered without feet | met | F | Assumption |
| A-08 | Cross members stand under the supports of the machine | met | F | User |
| A-09 | Lifting is tested once with 1.25 times the load | test | F | Assumption |

## Blackbox

Overall function: **pass weight on to the floor**

| Flow | Input | Output |
|---|---|---|
| Energy | Weight of the machine, lifting force | Force into the floor or the crane |
| Material | none | none |
| Signal | Dimensions and weight of the machine | Height of the bearing surface |

Disturbances: uneven floor, jerks while lifting, moisture.

## Function structure

```mermaid
flowchart LR
  M["Machine"] --> A["TF-01 Carry edges and supports"] --> B["TF-02 Level out"] --> F["Floor"]
  K["Crane"] --> H["TF-03 Lift"] --> A
```

## Solution variants

1. **Bent C-rails with welded cross members:** Sheet metal, galvanised. Laser cutting and bending, every length possible.
2. **Welded hollow sections:** Very stiff, but closed sections need extra openings for lifting tubes and nuts for the feet.
3. **Bolted aluminium profiles:** No welding, but expensive and softer at the same height.

## Evaluation

| Criterion | Weight | C-rails | Hollow sections | Aluminium |
|---|---|---|---|---|
| Adapts to every machine | 35 % | 4, flat pattern follows the dimensions | 3, sawing to length | 4 |
| Lifting and feet | 25 % | 4, holes are cut along | 2, extra parts | 3 |
| Cost | 25 % | 4 | 3 | 1 |
| Stiffness | 15 % | 3, open section | 4 | 2 |

The **bent C-rails** are chosen. The scores are an estimate without an independent reviewer.

## Sizing

**Lifting:** Two tubes go through the holes of the rails. The FEM loads one rail with half the weight of the machine at 2 g. The worst case is the longest rail of 3000 mm at the smallest height of 100 mm:

| Weight | Sheet | Height | Safety against yielding |
|---|---|---|---|
| 350 kg | 3 mm | 100 mm | 2.1 |
| 500 kg | 4 mm | 100 mm | 2.1 |
| 700 kg | 5 mm | 100 mm | 2.1 |
| 1000 kg | 6 mm | 100 mm | 1.9, too little |
| 1000 kg | 6 mm | 120 mm | 2.6 |

That is where the thresholds of the rulebook come from: RB-03 to RB-05 for the sheet, RB-09 for the height.

**Feet:** Each foot may carry 2000 N. The weight is spread over all feet, plus 50 % because one of them may hang in the air. RB-02 derives the number from it. RB-01 asks for three feet per side above 2400 mm.

**Not calculated:** weld seams, the floor under the feet, earthquakes, screws between machine and frame.

## Shape

Origin at the lower front corner of the frame, X along the length, Y to the rear, Z upwards. The flanges of the rails point inwards, so that the outside is flush with the machine. The cross members are welded between the webs and stand clear of the bends. Sealing tape lies on top, lugs at the ends hold the machine sideways.

**Connection:** The connection `top` describes the lower front corner of the machine on top of the tape. It follows length, width, both supports and weight of whatever stands on it.

## Assumptions and open points

- All sheet thicknesses, loads and limits are general guide values and have to be confirmed.
- The machine spreads its weight evenly over both rails. A very lopsided machine needs its own calculation.
- Lifting only with two tubes and a spreader.
- The levelling foot is a dummy, a real one comes with a part number from the purchasing department.
