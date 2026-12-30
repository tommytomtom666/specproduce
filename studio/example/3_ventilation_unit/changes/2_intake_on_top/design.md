## Concept

Air enters through the hood, passes the collar downwards and turns in the chamber towards the filter. The chamber is part of the filter section, so the filter door becomes wider and also gives access for cleaning.

## Interfaces to what exists

- The opening starts 110 mm behind the front end and ends 10 mm before the filter frame. It keeps 40 mm distance from the panel edge, so the panel clamps stay free.
- The PVC reveal separates outer and inner sheet, the thermal break stays closed.
- Collar and roof do not touch. The upstand is welded to the roof sheet, the hood sits on the upstand. The roof can be lifted off together with the hood.

## Calculations

2500 m³/h through 384 mm × 590 mm: 3.1 m/s. The gap between rim and hood has the same area as the opening, 120 mm high.

Rain: the hood skirt ends 28 mm below the rim and stands out by more than the height of the gap, so rain at 45° does not reach the rim.

## Decisions

- **Own chamber** instead of a deeper filter section: distance and inflow of the filter stay as calculated.
- **Collar passes through the roof without contact**, so that movement of the roof and rain on it do not reach the ceiling.
- **Middle rail shortened**: beside the opening the welded upstand stiffens the roof sheet.
- The opening through ceiling and roof becomes the tool `tools/roof_opening.py`, since exhaust air on top would need the same.
