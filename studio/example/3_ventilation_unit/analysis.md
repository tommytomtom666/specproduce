## Task

Wanted is a ventilation unit with filter, fan, heat exchanger and doors, together with production drawings and a thermally broken frame. Air volume, size, pressure and place of installation were not given. **Goal:** Develop a unit that filters, heats and moves 2500 m³/h and in which no metal passes from inside to outside. Control, wiring, duct network and the choice of specific purchased parts are not included.

## Requirements

| No. | Requirement | Target | Type | Source |
|---|---|---|---|---|
| A-01 | Filter, heat exchanger, fan in this order | met | F | User |
| A-02 | Doors on filter and fan section | ≥ 2 | F | User |
| A-03 | Metal inside and outside separated | ≥ 4 mm | F | User, figure assumed |
| A-04 | Thermal bridging factor kb at the corner profile | ≥ 0.75 | F | Assumption |
| A-05 | Production drawings, sheets with flat pattern | all made parts | F | User |
| A-06 | Violated bending rules | 0 | F | Assumption |
| A-07 | Interference of the parts | ≤ 1 mm³ | F | Assumption |
| A-08, A-09 | Air velocity at filter and heat exchanger | ≤ 2.5 m/s | F | Assumption |
| A-10, A-11 | Posts at 1000 Pa | ≤ 2.7 mm, safety 1.5 | F | Project note, class D1 |
| A-12, A-13 | Motor bracket and side rail at 2 g | safety 2 | F | Assumption |
| A-14 to A-16 | Filter door: opening, interference, force per hinge | ≥ 90°, ≤ 1 mm³, ≤ 500 N | F | Assumption |
| A-17 | Vibration force in the dampers | ≤ 20 % of the unbalance | F | Assumption |
| A-18, A-19 | Clearance when changing the filter | ≥ 20 mm | F | Assumption |
| A-20 | Depth with fittings | ≤ 900 mm | W | Assumption |
| A-21 | Airtightness | by class, check yourself | F | Assumption |

## Blackbox

Overall function: **condition air**

| Flow | Input | Output |
|---|---|---|
| Energy | Electricity, heating water | heated air, pressure rise, motor heat, vibration |
| Material | Outdoor air 2500 m³/h, dust | filtered air, dust in the filter, condensate |
| Signal | Speed setpoint | none |

Disturbances: negative and positive pressure, condensation on cold spots, unbalance, shocks during transport.

## Function structure

```mermaid
flowchart LR
  A["Outdoor air"] --> F["TF1 filter"] --> W["TF2 heat"] --> V["TF3 move"] --> Z["Supply air"]
  W --> K["Drain condensate"]
  G["TF4 enclose and insulate"] --- R["TF5 carry loads"]
  R --- T["TF6 break thermal bridges"]
  G --- Z2["TF7 provide access"]
```

## Solution variants

1. **Composite profile with PA strips:** inner and outer profile of aluminium, connected only by glass-fibre reinforced strips. Stiff and separable, but two dies and one joining step.
2. **One-piece aluminium profile with plastic cap:** a hollow profile carries, a cap covers the metal inside. Cheap, but heat still flows through the profile.
3. **Self-supporting panels without frame:** best insulation, but doors and individual panels are hard to open and replace.

## Evaluation

| Criterion | Weight | Composite profile | One-piece with cap | Without frame |
|---|---|---|---|---|
| Thermal separation | 30 % | 3, strips remain as a small bridge | 1, metal passes through | 4, no frame |
| Stiffness | 20 % | 4, two chambers at a distance | 3, one chamber | 2, panels only |
| Production cost | 20 % | 2, composite profile | 4, one profile | 3, few parts, much gluing |
| Assembly and maintenance | 20 % | 3, panels individually removable | 3, same | 1, glued |
| Cleanability inside | 10 % | 3, few edges | 2, gap at the cap | 4, smooth |

Decision: **composite profile with PA strips**, because it is the only solution with replaceable panels that achieves the required separation. The scores are engineering estimates.

## Sizing

- **Filter:** 2500 m³/h = 0.694 m³/s over 0.592 m × 0.592 m gives 1.98 m/s.
- **Heat exchanger:** free area 0.56 m × 0.56 m gives 2.21 m/s. Heating from 0 to 25 °C: 0.694 m³/s · 1.2 kg/m³ · 1.005 kJ/(kg K) · 25 K = **20.9 kW**. At a spread of 15 K that is 1.2 m³/h of water, about 0.5 m/s in the DN 25 pipe.
- **Fan:** 0.694 m³/s · 550 Pa / 0.55 = **694 W**. Pressure and efficiency are assumed.
- **Posts (FEM):** 1000 Pa on half the neighbouring fields is 469 N. Deformation 0.06 mm, safety 36. The post is clearly oversized, material can be saved here.
- **Motor bracket (FEM):** The first design with 3 mm sheet without stiffening reached 348 MPa and 5.3 mm at 2 g, so safety 0.7. With two gusset plates it is 83 MPa and 0.6 mm, safety 2.8.
- **Side rail during crane lifting (FEM):** half the unit mass at 2 g, held in the crane holes: 94 MPa, safety 2.5. Right at the edge of the hole the FEM calculates a local peak of 323 MPa, the support is assumed as a point there. For real use, provide a reinforcing washer or a crane tube.
- **Thermal bridge at the corner profile (FEM):** kb = 0.93 with PA strips, 0.78 with continuous aluminium. At 20 °C inside and 0 °C outside the coldest point inside is 14.4 °C instead of 5.6 °C.
- **Filter door (MuJoCo):** 8.1 kg. With free-running hinges it hit the stop after 20 N of hand force and loaded the hinge with about 870 N. With friction hinges (3 Nm in total, some damping) it stops at about 101°, with 91 N acting per hinge.
- **Vibration (MuJoCo):** unbalance G 6.3 at 2400 rpm and 4 kg rotor: 6.3 N. Unit of 27.6 kg on four dampers with 22 N/mm: natural frequency 9 Hz, 0.5 N is transmitted, i.e. 8 %.

## Shape

Air flows in X: filter section 620 mm, coil section 560 mm, fan section 820 mm, together 2000 × 800 × 800 mm on a 100 mm base frame. The operating side is y = 0 with both doors and the pipe connections.

- **Frame:** outer profile 10 mm thick, inner profile 20 × 20 mm, 26 mm apart with 2.5 mm PA strips in between. Corners made of PA6 GF30.
- **Panels:** 50 mm, two sheet metal trays of 1 mm each with a 10 mm gap, plastic strip and mineral wool in between. Fixed panels are held by 72 clamps that are screwed only into the outer profile.
- **Doors:** hinges outside, two lever latches each. The filter is pulled out sideways after loosening four clamps.
- **Penetrations:** pipes and drain sit in plastic rings.

## Assumptions and open points

- All purchased parts are placeholders. Fan, heat exchanger and filter must be recalculated with manufacturer data.
- Material values, bending rules and heat transfer coefficients are common values from expert knowledge, without a source.
- Open: access protection of the fan door, siphon at the drain (the tray area is under negative pressure), tightness of the open sheet corners, connection of the profiles in the corner node, screws and rivets.
- The thermal calculation only shows the corner profile. For a class to EN 1886 the whole unit counts, measured on the test bench.
