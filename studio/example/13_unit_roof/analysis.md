## Task

Machines that stand outdoors need a roof, and each one has another length, width and air intake. **Goal:** Develop a weather roof as a project of its own that other projects can carry. Length, width and the place of the opening come from the machine through a connection. What follows from them for rails and limits is in the rulebook of the roof. In return the roof tells the machine its weight and whether it has an opening.

## Requirements

| No. | Requirement | Target | Type | Source |
|---|---|---|---|---|
| A-01 | Covers the whole machine with an overhang, for all sizes | met | F | User |
| A-02 | Has an opening for an air duct, its position comes from the machine | met | F | User |
| A-03 | Upstand above the roof at the opening | ≥ 80 mm | F | Assumption |
| A-04 | Skirt of the hood reaches below the rim of the sleeve | ≥ 25 mm | F | Assumption |
| A-05 | Drains to the rear, air passes below the roof | ≥ 1.5°, ≥ 40 mm | F | Assumption |
| A-06 | Safety of the roof sheet against yielding under snow | ≥ 1.5 | F | Assumption |
| A-07 | Sag of the roof sheet under snow | ≤ 5 mm | F | Assumption |
| A-08 | Pull on every screw in the wind | ≤ 500 N | F | Assumption |
| A-09 | Parts do not interfere | ≤ 1 mm³ | F | Methodology |
| A-10 | All bent parts comply with the bending rules | 0 violations | F | Methodology |
| A-11 | Tight at joints, screws and opening | test | F | Assumption |

## Blackbox

Overall function: **keep rain and snow off, let air through**

| Flow | Input | Output |
|---|---|---|
| Energy | Snow load, wind | Force into the edges of the machine |
| Material | Rain, snow, outdoor air | Water to the rear, air to the machine |
| Signal | Dimensions of the machine, place of the opening | Weight of the roof, opening yes or no |

Disturbances: wind from below, driving rain, sheets that are not perfectly flat.

## Function structure

```mermaid
flowchart LR
  R["Rain, snow"] --> D["TF1 Keep off"] --> W["Water to the rear"]
  D --> L["TF2 Pass the load on"] --> M["Machine"]
  A["Outdoor air"] --> O["TF3 Let through"] --> M
```

## Solution variants

1. **Bent sheets on rails:** Laser cut and bent, air passes between machine and roof.
2. **Trapezoidal sheet:** Bought by the metre, needs its own frame and closures at the ribs.
3. **Sandwich panels:** Insulated, but thick and hard to seal at an opening.

## Evaluation

| Criterion | Weight | Bent sheets | Trapezoidal sheet | Sandwich panels |
|---|---|---|---|---|
| Tightness | 35 % | 3 | 2, open ribs | 3 |
| Adapts to different machines | 30 % | 4, the blank follows the dimensions | 3 | 2 |
| Production cost | 25 % | 4 | 3 | 2 |
| Mass | 10 % | 3 | 3 | 2 |

The **bent sheets on rails** are chosen. The scores are an estimate without an independent reviewer.

## Sizing

**Snow:** A strip of the 2 mm sheet lies on three or four rails. At the default of 1.5 kN/m² and 375 mm between the rails it sags 1.2 mm with a safety of 3.5 against yielding. At 3 kN/m² and 383 mm it sags 2.5 mm with a safety of 1.7. Above 500 mm between two rails (440 mm with more than 2 kN/m² snow) the rulebook adds the fourth rail.

**Wind:** Suction of 1.12 kN/m² pulls with about 110 to 140 N on every screw.

**Opening:** The cut-out is part of the flat pattern. Around it stands a welded upstand of 90 mm, a sleeve goes down over the collar of the machine, and a hood covers both. The gap below the hood has the same area as the opening. The middle rails end in front of the opening and go on behind it, and a joint between two roof sheets moves out of its way.

**Sheet format:** Roof sheets are cut from sheets 1500 mm wide, so a wide machine gets a smaller overhang (RB-06).

Snow and wind depend on the place of installation, and the values here are general guide values. This is no proof of stability.
