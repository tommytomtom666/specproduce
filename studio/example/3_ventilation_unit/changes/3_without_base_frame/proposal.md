## Why

The base frame becomes a project of its own, so that the same frame can carry different units and can be exchanged without touching the unit. For that the unit has to do without its built-in rails.

## What Changes

- New option **own base frame** in the configurator, on by default
- Without it rails K35 and cross members K36 are left out, everything else stays as it is
- The calculation for crane lifting only applies with the own base frame

## Not Included

- The separate base frame itself, it is the sample project "Base frame for machines"
- Screws between unit and frame

## Impact

- K35 and K36 become optional
- Connection *Bearing surface* in connections.yaml: length, width, position of the two posts and weight
