## Concept

A second skin above the ceiling: three C-rails of increasing height run along the unit, the roof sheet lies on them with a slope to the rear. Air can pass between ceiling and roof, so condensation dries and the sun does not heat the ceiling.

## Interfaces to what exists

- The rails stand on the outer aluminium profile, 10 mm behind its edge. They touch metal on the outside only, the thermal break stays closed.
- The front rail runs next to the panel clamps (they reach from y = 44 mm to 73 mm), so panels can still be removed after taking off the roof.
- Drip edges end above the doors, which still open.

## Calculations

Strip of the roof sheet, 1 mm wide, over two spans of l = 375 mm with q = 1.5 kN/m²:

$w = q l^4 / (185 E I) = 1.1$ mm, $\sigma = q l^2 / 8 / (t^2/6) = 40$ N/mm², safety 3.5 against 140 N/mm².

Uplift: 1.12 kN/m² on 2.2 m² spread over 24 screws, about 100 N each.

## Decisions

- **Slope to the rear**, because doors, latches and pipes are at the front.
- **EPDM wedge between rail and sheet** instead of sloping rails: the rails stay simple right-angled bent parts.
- **Two sheets above 2900 mm**, because the blank has to fit on 3000 mm.
- Roof and loads become tools of the project, `tools/flat_roof.py` and `tools/roof_loads.py`, since every weatherproof casing needs them.
