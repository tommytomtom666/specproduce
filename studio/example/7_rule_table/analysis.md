## Task

Available are pressed wood panels, a climbing rope and a saw. **Goal:** Develop a table that is stabilised by visibly tensioned ropes and can be built with the saw alone. This table is the rope cross table in a version that also works when long and wide: centre supports and a split top are added according to the rulebook of the project. The first design used the rope only to tie down the top. But the rope should also look good and carry load.

## Requirements

| No. | Requirement | Target | Type | Source |
|---|---|---|---|---|
| A-01 | Only pressed panels and climbing rope | met | F | User |
| A-02 | Only saw cuts from the edge, no drilling | 0 | F | User |
| A-03 | Parts do not interfere | ≤ 1 mm³ | F | Methodology |
| A-04 | Load at the table end before the table tips | ≥ 75 kg | M | Assumption |
| A-05 | Safety against fracture with 50 kg on the long edge | ≥ 2 | M | Assumption |
| A-06 | Deformation with 50 kg on the long edge | ≤ 5 mm | W | Assumption |
| A-07 | Ropes stabilise: travel at 100 N lengthwise, rope crosses only | ≤ 15 mm | F | User, figures assumed |
| A-08 | Every part fits on the raw panel | met | F | Methodology |
| A-09 | Legroom between the sides | ≥ 600 mm | W | Assumption |
| A-10 | Raw panels needed | ≤ 1 | W | Assumption |
| A-11 | Rope length | ≤ 20 m | W | Assumption |
| A-12 | Rope above the table surface | ≤ 13 mm | W | Assumption |

## Blackbox

Overall function: **carry objects**

| Flow | Input | Output |
|---|---|---|
| Energy | Weight force, sideways knocks, rope tension | Force into the floor |
| Material | Objects on the top | the same objects at table height |
| Signal | none | none |

Disturbances: uneven floor, moisture, stretching of the rope, inaccurate saw cuts.

## Function structure

```mermaid
flowchart LR
  L["Load"] --> A["TF-01 Carry load"] --> B["Floor"]
  S["Knock"] --> W["TF-02 Hold right angle"] --> A
  P["Table top"] --> H["TF-03 Hold top"] --> A
  A --> U["TF-04 Compensate unevenness"] --> B
```

## Solution variants

1. **Rope cross with strut:** Two sides, held apart by a strut at the bottom and the table top above. Two tensioned diagonals run between them. This is a real truss: wood takes compression, rope takes tension.
2. **Rope-tensioned floating table:** Two frames hang together only by ropes. Looks the most spectacular, but needs a rope that hardly stretches.
3. **High longitudinal board, rope only at the top:** the first design. Very stiff, but the rope is only decoration.

## Evaluation

| Criterion | Weight | Rope cross | Floating table | Longitudinal board |
|---|---|---|---|---|
| Rope visible and load-bearing | 35 % | 4, large cross | 4, everything hangs on the rope | 1, only four lashings |
| Buildable with a saw only | 25 % | 4, edge cuts only | 2, frame corners hard to join | 4, edge cuts only |
| Stability | 25 % | 3, depends on the tension | 1, rope stretches | 4, stiff through wood |
| Legroom | 15 % | 3, cross only at the back | 3 | 4 |

The **rope cross with strut** is chosen. The scores are an estimate without an independent reviewer.

## Sizing

**Stiffness of the rope crosses:** The calculation covers the unfavourable case that all slotted joints are loose and only the ropes hold. A single rope may stretch by at most 10 % at 80 kg, which gives EA = 785 N / 0.10 = 7850 N. Per loop k = 4 · EA · cos² / length, both diagonals act together. With 100 N at table height, about 10 kg of sideways pull, the top moves by 13 mm. In the real table the web and friction help, so it is less.

**Tension needed:** The calculation only holds as long as no diagonal goes slack. For that each strand needs at least about 60 N of pretension. You can manage that by hand with a loop as a pulley.

**Strut:** The diagonals pull the feet inwards. The strut holds against it. The ropes run past it on the outside and lock it into its slots.

**Tipping at the end:** The table tips from about 79 kg on the table end. This only holds as long as the top is tied down.

**Bending at the long edge:** The FEM (case `edge`) gives 3.3 MPa at 50 kg, the chipboard withstands 11 MPa. The edge gives way by 6.8 mm, the wish of 5 mm is missed. A thicker panel or a narrower table helps.

**Long and wide tables:** The thresholds are in the rulebook, not in the code. The table shows what they are based on, each with 50 kg on the long edge in the middle of a bay.

| Length × width × thickness | Centre supports | Deformation | Safety against fracture |
|---|---|---|---|
| 1500 × 640 × 19 mm | 0 | 9.8 mm | 3.1 |
| 1510 × 640 × 19 mm | 1 | 3.5 mm | 3.3 |
| 2000 × 640 × 19 mm | 1 | 6.2 mm | 3.4 |
| 2400 × 640 × 19 mm, split | 2 | 7.7 mm | 3.5 |
| 1200 × 900 × 19 mm | 0 | 9.1 mm | 2.9 |
| 1200 × 900 × 22 mm | 0 | 6.3 mm | 3.6 |

**Panel joint:** Two centre supports stand 60 mm to the left and right of the joint. 50 kg on the corner at the joint give 0.3 mm.

**Not calculated:** shocks, the open gap between the halves of the top, breaking of the wooden tongues between the notches, creep of rope and chipboard.

## Shape

Origin on the floor below the table centre, X is the length, +Y is the back. A narrow web supports the top in the middle. The strut lies flat and sits in both sides at the back. Each diagonal is a loop of two parallel strands that goes around the side at both ends. The diagonals lie one behind the other and do not touch. Centre supports are as wide as the top at the top and narrower at the bottom so that strut and cross ropes can pass. Like the sides, they slot into the web. The default is one cross at the back so that there is room for the legs at the front. With two crosses, as on the coffee table, it can also be seen from the front.

## Building

1. Mark out and saw the parts according to the cutting plan, the long cuts first. The DIY store can do this.
2. Saw the slots: two parallel cuts, then clear the bottom in small steps with the jigsaw. Check on an offcut beforehand that the panel fits with 1 mm of clearance.
3. Saw the rope notches in the same way. Break edges where the rope runs. Only 30 mm of wood remains between the notches, saw slowly there.
4. Saw the V-notches of the sides with two slanted cuts.
5. Cut the rope: four pieces of 1.7 m for the top, two pieces of 3.3 m for the cross. Tape the cutting point first, then carefully melt the ends.
6. Set up the sides, insert the web from above, push in the strut from behind, put on the top and tie it down at the four corners.
7. Insert the cross ropes: first the diagonal that lies further inside, then the outer one. Tension both alternately until the table stands straight. The two diagonals between the sides must be equally long.
8. To tension, tie a figure-eight loop in one end, pull the other end through, tension it back and knot it.
9. Retension after a few days.

## Assumptions and open points

- Size, panel thickness, raw panel and rope are assumed. All of it can be changed in the configurator.
- The values apply to P2 chipboard. OSB, MDF or old worktops differ.
- A climbing rope that has been cut up must never be used for climbing again.
- Pressed board swells when wet. The table belongs indoors, seal the cut edges.
- Knots are not modelled. A slack rope makes the table wobble.
- Old ropes can stretch more than calculated.
