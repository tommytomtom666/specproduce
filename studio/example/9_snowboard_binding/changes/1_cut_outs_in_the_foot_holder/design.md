## Concept

The load runs from the strap screw down the wall into the sole plate. Webs that lean alternately to the left and right carry it as a truss. The pockets start 9 mm above the sole plate, so the corner between wall and plate stays closed and stiff.

The sole plate gets one window towards the heel and one towards the toe. It keeps a frame all round, and a ring of one web width around the seat of the disc, because the disc clamps there.

## Interfaces to what exists

- The pockets end 2 mm below the heel hoop and 15 mm below the hole of the ankle strap.
- At the sloping edge towards the toe a rim of 9 mm remains.
- The row ends 4 mm before the toe strap.
- The windows are narrower than the footbed, which lies on the frame on all sides.

## Calculations

Pull at the strap 500 N per side. In the worst case a single web of 9 mm x 6 mm takes all of it: $\sigma = 500 / 54 = 9.3$ N/mm², safety 9.7 against 90 N/mm². Bending adds to this, FEM checks it when a version with cut-outs is built.

## Decisions

- **Truss instead of round holes:** with the same smallest web it saves more mass.
- **Corner radius 4 mm** against notch stress and for moulding.
- **Webs at least 8 mm wide**, so that the melt fills them and they survive a blow in the cold.
- The row of pockets becomes the tool `tools/lightening.py`. Highback and other parts of the project can use it later.
