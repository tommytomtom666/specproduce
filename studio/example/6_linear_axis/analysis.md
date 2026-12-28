## Task

The parts library contains eight uploaded purchased parts with STEP model, technical data, purpose and assembly note. **Goal:** a motorised linear axis whose own plates and brackets adapt to these parts.

## What comes from the library

| Article | Task | What the design uses of it |
|---|---|---|
| 17HS19-2004S1 | Drive | hole spacing, pilot, shaft, holding torque |
| COUPLING-5X8 | Connect motor to lead screw | length and both bores |
| KFL08 | Support lead screw | hole spacing, thickness |
| SHF8 | Hold shafts | hole spacing, thickness, width |
| SC8UU | Guide carriage | hole pattern, axis height, static load rating |
| TR8X8-NUT | Create feed | spigot, bolt circle, lead |
| 23HS22-2804S, COUPLING-6.35X8 | Alternatives | the same details, other values |

The values are listed for each article under *Technical data* with their source. The code says, for example, `data("K08")["hole_spacing_mm"]` instead of the number 31.

## Requirements

{{requirements}}

## Blackbox

Overall function: **move load in a straight line**

| Flow | Input | Output |
|---|---|---|
| Energy | electrical power for the stepper motor | feed force, heat |
| Material | Load in start position | Load in target position |
| Signal | Step pulses | Position of the carriage |

Disturbances: misalignment between motor and lead screw, uneven height of the shafts, dirt on lead screw and shafts.

## Function structure

```mermaid
flowchart LR
  E["Power"] --> A["TF-01 Create rotation"] --> D["TF-04 Compensate misalignment"] --> B["TF-02 Convert to feed"] --> S["Carriage"]
  L["Load"] --> S
  S --> C["TF-03 Guide carriage"] --> G["TF-05 Hold in position"]
  B --> G
```

## Solution variants

1. **Lead screw between bearing plates:** Two identical plates carry lead screw and shafts. The motor sits outside on a plate of its own and only delivers torque.
2. **Timing belt with idler:** faster, but does not use lead screw, nut, coupling and flange bearing. The carriage does not hold without power.
3. **Lead screw directly on the motor:** saves a plate and a bearing. The feed force then presses on the motor shaft.

## Evaluation

{{evaluation}}

The **lead screw between bearing plates** is chosen. The scores are an estimate without an independent reviewer.

## Sizing

**Drive.** Feed 60 N, plus acceleration and rolling friction of the moving mass. With Tr8×8 and friction 0.2 the efficiency is about 59 %. Half the holding torque is assumed because a stepper motor loses torque with speed. The NEMA 17 thus has a good twice the requirement. At 150 N it is no longer sufficient (reserve 0.89), the NEMA 23 is (1.86).

**Self-locking.** The lead angle of 20° is larger than the friction angle of just under 12°. The lead screw does not lock itself. Installed vertically, the load would sink without power, so the design only applies horizontally.

**Guide.** Two bearing forces per shaft, shaft ends calculated as hinged. The deflection grows with the third power of the length. At 3 kg the stroke of 200 mm works, at 400 mm no longer. Then thicker shafts are needed, i.e. other articles.

**Nut bracket.** Bent part of 3 mm S235JR. FEM under the feed force. In aluminium the safety at 150 N would have dropped below 3.

**Axial force.** It passes through the set screws of a flange bearing into the bearing plate. The manufacturer gives no load rating for this, this verification is missing.

## How the made parts adapt

- **Axis height:** half the motor width or half the length of the flange bearing, whichever is larger, plus 3 mm.
- **Guide shafts:** lie so far above the lead screw that the nut bracket under the carriage can still be bent.
- **Motor plate:** hole pattern, pilot and width follow the motor.
- **Distance from motor plate to bearing plate:** follows from motor shaft, coupling and bearing thickness.

## Swapping components

Motor and coupling can be chosen in the configurator because there are alternatives with the same exchange group. If you only swap the motor, you see A-06 violated: shaft 6.35 mm in a bore of 5 mm. With the matching coupling the check passes again.

## Subassemblies

{{subassemblies}}

## Parameter

{{parameter}}

## Screws (not modelled)

| Place | Screw | Number |
|---|---|---|
| Motor NEMA 17 on motor plate | M3 × 14, with 8 mm plate M3 × 12 | 4 |
| Flange bearing on bearing plates | M4 × 12 | 4 |
| Shaft supports on bearing plates | M5 × 14 | 8 |
| Linear bearings on carriage plate | M4 × 16 | 16 |
| Nut bracket on carriage plate | M4 × 20 with nut | 2 |
| Flange nut on bracket | M3 × 12 with nut | 4 |
| Plates on base plate | M5 × 14 | 6 |

## Assembly

1. Screw flange bearings and shaft supports loosely to the bearing plates, put both plates and the motor plate on the base plate.
2. Screw nut bracket with flange nut and linear bearings to the carriage plate, everything loose.
3. Slide the shafts through the bearings into the shaft supports, turn the lead screw through bearing and nut.
4. Move the carriage over the whole travel, tightening first the shafts, then bearings and nut.
5. Put the coupling on the lead screw, insert the motor and screw it on. Clamp the coupling last.

## Open

- Upload manufacturer STEP files of the purchased parts and re-measure the dimensions of the nut.
- Ask the supplier for load ratings of the flange bearing and torque of the coupling.
- Add limit switches, cover and cable routing.
