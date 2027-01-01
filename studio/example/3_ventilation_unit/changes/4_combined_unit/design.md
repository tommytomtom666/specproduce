## Concept

A combined unit is two units of the same casing on top of each other. The supply air runs through the upper one in the direction of x, the extract air through the lower one against it. So outdoor air and exhaust air are at the same end of the unit, and the building side is at the other.

The internals of the extract unit are the same parts, mirrored. Its filter sits below the supply fan and its fan below the supply filter. All posts therefore stand on top of each other and the load goes straight down.

## Interfaces to what exists

- **Casing**: bearing strips of 10 mm lie on the outer profiles and posts, clear of the panel clamps. Four connector plates hold both casings at the corners.
- **Rotary heat exchanger**: the wheel sits in the middle of the coil section and reaches through an opening in the floor of the upper and the ceiling of the lower unit. A plastic ring lines the opening and keeps inner and outer sheets apart.
- **Coils joined by pipes**: one coil per unit, two pipes in front of the operating side, the pump in one of them. No opening between both air streams.
- **Separate roof**: its weight arrives through the connection as `roof_weight`, so that the base frame below carries it as well.
- **Roof and intake on top**: both belong to the upper unit, so they fit without a change.

## Decisions

- **Supply unit on top**: only there can the intake come through the ceiling.
- **Whole numbers for the choices**: every fan, heat exchanger and filter has one value of one parameter. Rules can limit them like any other dimension.
- **EC fans hang on the fan wall**: no bracket and no dampers. The large one needs two stiffeners, the FEM gave a safety of 0.7 without and 2.2 with them.
- **No built-in base frame for the combined unit**: at about 680 kg the rails of 3 mm only reach a safety of 1.1 when lifted. The separate base frame chooses its sheet by the weight.
- **Fans and heat exchangers as tools**: `tools/fans.py` and `tools/heat_exchangers.py` only know dimensions, so another unit can use them as well.

## Door of a wide filter section

A combined unit has a filter section of at least 790 mm, and with the intake on top the filter door covers the chamber as well. With the same push of 0.7 s this wide door slammed into its stop and the force at the hinge went up to 1270 N. The motion now lets the person let go as soon as the door swings on to about 97° by itself. The force at the hinge stays below 270 N.
