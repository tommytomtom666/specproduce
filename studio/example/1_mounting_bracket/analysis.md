## Task

A light device is to be fastened to a wall with four M6 screws. **Goal:** Develop a mounting bracket 80 × 60 × 40 mm that carries 100 N and takes few operations to make. Screws, wall plugs and wall are not included.

## Requirements

| No. | Requirement | Target | Type | Source |
|---|---|---|---|---|
| A-01 | Width | 80 mm | F | Given |
| A-02 | Depth of base leg | 60 mm | F | Given |
| A-03 | Height of wall leg | 40 mm | F | Given |
| A-04 | Holes for M6 | 4 pieces | F | Given |
| A-05 | Edge distance of the holes | ≥ 1.5 · d | M | Assumption |
| A-06 | Mass | ≤ 0.30 kg | W | Assumption |
| A-07 | Load capacity | 100 N at 47 mm lever arm | F | Assumption |

## Blackbox

Overall function: **hold device**

| Flow | Input | Output |
|---|---|---|
| Energy | Weight force 100 N | Screw forces in the wall |
| Material | Device | Device in fixed position |
| Signal | none | none |

Disturbances: knocks during installation, moisture.

## Function structure

```mermaid
flowchart LR
  K["Weight force"] --> A["TF-01 Take up device"] --> B["TF-02 Redirect load"] --> C["TF-03 Lead force into wall"] --> W["Wall"]
```

## Solution variants

1. **Bent part:** one sheet, bent once. Cheap and easy to change, but the lowest stiffness.
2. **Welded bracket with rib:** very stiff, but needs three blanks and weld seams.
3. **Milled aluminium part:** light and accurate, with a lot of machining.

## Evaluation

| Criterion | Weight | Bent part | Welded bracket | Milled part |
|---|---|---|---|---|
| Production cost | 40 % | 4 | 2 | 1 |
| Stiffness | 30 % | 2 | 4 | 3 |
| Mass | 15 % | 3 | 2 | 4 |
| Ease of change | 15 % | 4 | 3 | 3 |

The **bent part** is chosen. At 100 N its stiffness is sufficient, and it needs only two operations.

## Sizing

Bending of the base leg at the bend line, lever arm 47 mm (hole centre to wall):

- Bending moment M = 100 N · 47 mm = 4700 N·mm
- Section modulus W = b · t² / 6 = 80 · 4² / 6 = 213 mm³
- Stress σ = 4700 / 213 = 22 MPa, permissible 157 MPa (assumption), safety against the permissible value 7.1

So strength is not the governing factor. The sheet thickness of 4 mm was chosen with stiffness in mind, a deformation has not been calculated.

## Shape

Origin at the outer bend edge, centre of the width. X runs along the width, Y along the base leg, Z upwards. The inner radius equals the sheet thickness, the outer radius twice the thickness.

## Assumptions and open points

- The load is static and acts at the two holes of the base leg.
- Dry indoor space, so galvanised sheet is sufficient.
- The load capacity of the wall plugs is open.
