## Task

A strap binding for a snowboard: it holds the boot, can be turned to the desired stance angle and opens with two ratchets. **Goal:** a binding for boots up to 108 mm wide on boards with the 4 x 4 pattern. Not included: disc for channel boards, padding of the straps, mechanism of the ratchets.

## Requirements

| No. | Requirement | Type | Level | Test | Passed if | Source |
|---|---|---|---|---|---|---|
| A-01 | Fits boards with the 4 x 4 screw pattern | F | System | Measurement on the model | pattern_mm == 40 | User |
| A-02 | Stance angle can be set on the disc | F | System | Measurement on the model | stance_deg == 15 | User |
| A-03 | Two straps hold instep and toes, a highback supports the lower leg | F | System | Visual check | The pictures show an ankle strap over the instep, a toe strap over the toes and a highback behind the heel, all fastened to the foot holder. | User |
| A-04 | No interference between the parts | F | System | Measurement on the model | collision_mm3 <= 1 | Assumption |
| A-05 | The whole binding is light | W | System | Measurement on the model | mass_kg <= 1.2 | Assumption |
| A-06 | The disc clamps the foot holder and does not rest on the board | F | Subassembly B1 | Measurement on the model | disc_gap_mm >= 0.3 | Assumption |
| A-07 | Boots up to 108 mm wide fit between the side walls | F | Subassembly B2 | Measurement on the model | clear_width >= 108 | Assumption |
| A-08 | Foot holder withstands the pull of the ankle strap | F | Part K03 | FEM | fem_holder_safety >= 2.5 | Assumption |
| A-09 | Foot holder stays stiff so that steering is direct | F | Part K03 | FEM | fem_holder_deformation_mm <= 1.5 | Assumption |
| A-10 | Highback reaches the calf | F | Subassembly B3 | Measurement on the model | highback_top_mm >= 240 | Assumption |
| A-11 | The boot fits under the open ankle strap | F | Subassembly B4 | Measurement on the model | instep_room_mm >= 110 | Assumption |
| A-12 | Ratchets hold and open at -20 °C with gloves | F | Subassembly B4 | Physical test | Load test in the cold chamber with 500 N, then open with gloves. | Assumption |

## Function structure

```mermaid
flowchart LR
  B["Boot"] --> H["TF2 hold the heel"] --> P["TF1 connect to the board"] --> S["Board"]
  B --> R["TF4 hold instep and toes"] --> H
  B --> L["TF3 support the lower leg"] --> H
  B --> D["TF5 dampen"] --> P
```

## Solution variants and evaluation

| Criterion | Weight | Moulded foot holder with separate hoop | One-piece moulded chassis with hoop | Foot holder of bent aluminium sheet |
|---|---|---|---|---|
| Mass | 30 | 3 | 4 | 2 |
| Stiffness | 25 | 3 | 2 | 4 |
| Adjustability | 25 | 4 | 2 | 3 |
| Production cost | 20 | 3 | 3 | 2 |
| Utility value in % |  | 81.2 | 70 | 68.8 |

The hoop as a separate part wins because it can be moved to centre the heel. Moulded in one piece it would be lighter, but a different boot size would need another tool.

## Rough calculation

Pull of the ankle strap $F = 500$ N per side at $h = 66$ mm above the board. The side wall is 6 mm thick and about 80 mm long at the strap, so the tensile stress is $\sigma = F / A = 500 / (80 \cdot 6) = 1$ N/mm². The sole plate bends: lever from the wall to the seat of the disc $a = 59 - 46 = 13$ mm, $M = 500 \cdot 13 = 6500$ Nmm, section modulus of a 100 mm wide strip $W = 100 \cdot 8^2 / 6 = 1067$ mm³, $\sigma = 6$ N/mm². Large reserves against 90 N/mm², FEM checks it.

## Subassemblies and interfaces

| No. | Subassembly | Task | Interfaces | Parts |
|---|---|---|---|---|
| B1 | Mounting | Clamps the binding on the board at any stance angle | Stepped seat in the sole plate of B2, 4 x 4 pattern on the board | K01, K02 |
| B2 | Foot holder | Carries heel and sole, passes on steering forces | Seat for the disc, inner faces of the walls for the boot, screw holes for hoop and straps | K03, K04, K05, K06 |
| B3 | Highback | Supports the lower leg on the heel side | Two radial screws in the heel hoop | K07, K08 |
| B4 | Straps | Hold instep and toes, open quickly | Lie outside on the walls, one screw per side and strap | K09, K10, K11, K12 |

| Main dimension | Meaning | Value | Formula | Used by |
|---|---|---|---|---|
| `seat_diameter` | Diameter of the recess for the disc in the sole plate | 92 mm | fixed | B1, B2 |
| `clear_width` | Between the inner faces of the side walls | 112 mm | inner_width | B2, B4 |
| `holder_width` | Between the outer faces of the side walls | 124 mm | inner_width + 2 * wall_t | B2, B3, B4 |
| `wall_top` | From the board to the upper edge of the side walls at the heel | 88 mm | wall_height | B2, B3, B4 |

## Parameters

| Name | Meaning | Value | start | end | Unit |
|---|---|---|---|---|---|
| `base_length` | Length of the foot holder | 230 | 215 | 270 | mm |
| `inner_width` | Clear width for the boot | 112 | 104 | 130 | mm |
| `wall_height` | Height of the side walls at the heel | 88 | 76 | 105 | mm |
| `wall_t` | Thickness of the side walls | 6 | 5 | 8 | mm |
| `highback_height` | Height of the highback above the walls | 190 | 150 | 230 | mm |
| `forward_lean` | Forward lean of the highback | 12 | 0 | 25 | ° |
| `stance_angle` | Stance angle on the board | 15 | -30 | 30 | ° |
| `strap_force` | Design force of the ankle strap per side | 500 | 300 | 800 | N |

## Risks

- The wall edge under the ankle strap must not be sharp, otherwise the strap wears.
- Snow under the footbed freezes. The footbed closes the disc opening.
