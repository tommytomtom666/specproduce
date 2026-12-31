# Baby sock comfort temperature pod

Generated automatically from version 1. Please make changes to the design, not in this file.

Removable sock-pocket sensor that reports persistent foot-temperature trends to an iPhone through a room station; adult-supervised comfort indicator, not a medical device

## Requirements

| No. | Requirement | Type | Level | Target | Actual | Result |
|---|---|---|---|---|---|---|
| A-01 | Measure foot temperature through one sock-fabric layer and transmit a timestamped reading by Bluetooth Low Energy advertising | F | System | – | – | met |
| A-02 | Show the reading and a persistent-cool-foot notice on an iPhone without relying on Web Bluetooth in Safari | F | System | – | – | met |
| A-03 | Retain the pod in a sewn pocket on the outside of the ankle with an overlapping flap and one fabric layer at the temperature window | F | Subassembly B3 | – | – | check visually |
| A-04 | Closed pod length is 42 mm | W | Subassembly B1 | == 42 | 42 | met |
| A-05 | Closed pod width is 36 mm | W | Subassembly B1 | == 36 | 36 | met |
| A-06 | Closed pod height is 12 mm | W | Subassembly B1 | == 12 | 12 | met |
| A-07 | Modelled wearable mass including the simplified pocket is at most 15 g | M | System | <= 0.015 | 0.01297 | met |
| A-08 | Use no more than ten different component types | M | System | <= 10 | 10 | met |
| A-09 | Use no more than three subassemblies | M | System | <= 3 | 3 | met |
| A-10 | No unintended solid interference in the seated assembly | M | System | <= 1 | 0 | met |
| A-11 | The closed pod must not fit into the 31.7 mm diameter small-parts cylinder | M | Subassembly B1 | == 0 | 0 | met |
| A-12 | Battery, screws, lid and sensor window are not accessible or detachable without a tool; the USB seal is captive | M | Subassembly B1 | – | – | physical test needed |
| A-13 | Lid screws carry an assumed 20 N handling separation load with stress below 80 MPa | M | Part K09 | <= 80 | 4.348 | met |
| A-14 | Printed housing walls are at least 1.2 mm thick; the separate sealed metal thermal windows are dimensioned independently | M | Subassembly B1 | >= 1.2 | 1.2 | met |
| A-15 | Printed lid-to-base locating clearance is at least 0.2 mm per side | M | Subassembly B1 | >= 0.2 | 0.2 | met |
| A-16 | Accessible outside edges have a radius of at least 2 mm | M | Subassembly B1 | >= 2 | 2 | met |
| A-17 | In normal operation the hottest skin-side surface remains at or below 38 °C with 36 °C skin and 25 °C room | M | System | <= 38 | 36 | met |
| A-18 | The 100 mAh protected pack provides at least 48 h calculated runtime in normal operation | M | Subassembly B2 | >= 48 | 146.6 | met |
| A-19 | The 3.3 V rail retains at least 20 % current reserve at simultaneous peak load | M | Subassembly B2 | >= 20 | 52 | met |
| A-20 | Current reaches the electronics through both independent battery-line protections; USB reaches the battery only in charge state and through the charger | M | Subassembly B2 | – | – | met |
| A-21 | A USB cable cannot be inserted while the pod is seated in the pocket; charging requires removal from the sock | M | System | <= 0 | -3.45 | met |
| A-22 | In charge state the pod does not measure or issue comfort readings and explicitly reports charging/not measuring | M | System | – | – | met |
| A-23 | Default 50 mA charging does not exceed 0.5 C for the 100 mAh pack | M | Subassembly B2 | <= 0.5 | 0.5 | met |
| A-24 | In powered fault trials the independent pack/PPTC/thermal protection interrupts current within 10 s, the accessible surface stays at or below 48 °C, and no smoke or fire occurs | M | Subassembly B2 | – | – | physical test needed |
| A-25 | After a valid on-foot reading below 28 °C for 15 min, ask the adult to feel the chest or back of the neck; never state as fact that the baby is too cold | M | System | – | – | met |
| A-26 | After a valid on-foot reading above 36.5 °C for 15 min, issue an overheating-check note | M | System | – | – | met |
| A-27 | Warm-up, off-foot and lost/invalid contact states have their own messages and never produce a cold-baby or all-clear message | M | System | – | – | met |
| A-28 | No reading for 3 min produces no connection, never all fine | M | System | – | – | met |
| A-29 | Sensor communication or plausibility failure produces sensor fault and inhibits comfort decisions | M | System | – | – | met |
| A-30 | Phone page shows trend and the comfort-only limitations: adult nearby, not a medical device or baby monitor, no SIDS prevention, check chest or neck | M | System | – | – | met |
| A-31 | Optional ntfy push is off by default, uses only the entered topic without a child's name, and network loss cannot create a false all-clear | M | System | – | – | met |
| A-32 | Closed pod resists saliva, sweat and wipe cleaning without moisture reaching the battery or electronics | M | Subassembly B1 | – | – | physical test needed |
| A-33 | The perimeter gasket and captive USB plug have 0.15 to 0.25 mm designed compression at their sealing faces | M | Subassembly B1 | >= 0.15 | 0.2 | met |
| A-34 | The sock is washable only after the complete pod has been removed | M | Subassembly B3 | – | – | check visually |
| A-35 | No cord, cable loop, magnet or skin adhesive is present on the baby | M | System | – | – | check visually |
| A-36 | The pocket provides at least 2 mm total geometric ease in length and width around the pod | M | Subassembly B3 | >= 2 | 2 | met |
| A-37 | Pocket, seams and rigid pod do not constrict the ankle or create a pressure point | M | Subassembly B3 | – | – | physical test needed |
| A-38 | After inner/outer ambient compensation, assembled foot-temperature indication is within ±0.3 °C of a reference between 25 and 37 °C over the intended room, fabric and contact range | M | Part K05 | – | – | physical test needed |
| A-39 | Each printed housing part fits within the assumed 220 x 220 x 250 mm printer envelope | M | Subassembly B1 | == 1 | 1 | met |
| A-40 | No accessible product rail exceeds 5 V DC | M | Subassembly B2 | <= 5 | 5 | met |
| A-41 | Bounding parameter configurations remain within mass and interference limits | M | System | – | – | met |
| A-42 | Worn USB charging exclusion survives textile fit, tolerance and manipulation | M | System | – | – | physical test needed |
| A-43 | At least two closed-pod outer dimensions exceed 32 mm | M | Subassembly B1 | >= 2 | 2 | met |
| BB-heart_mark | Motif on the lid can be switched on and off and fits at all its dimensions | F | System | – | – | met |
| D-pod_length_mm | Minimum to maximum exterior x face of the closed pod, excluding textile | F | Subassembly B1, B2, B3 | == 42 | 42 | met |
| D-pod_width_mm | Minimum to maximum exterior y face of the closed pod, excluding textile | F | Subassembly B1, B2, B3 | == 36 | 36 | met |
| D-pod_height_mm | Skin-side window face at z=0 to the highest exterior lid face | F | Subassembly B1, B2, B3 | == 12 | 12 | met |
| D-housing_wall_mm | Thickness of the base side wall from exterior face to internal cavity face | F | Subassembly B1, B2 | == 1.2 | 1.2 | met |
| D-lid_fit_clearance_mm | Radial clearance per side between lid locating lip and base recess | F | Subassembly B1, B2 | == 0.2 | 0.2 | met |
| D-skin_window_thickness_mm | Skin-side exterior metal-window face to its interior thermal-pad contact face | F | Subassembly B1, B2, B3 | == 0.6 | 0.6 | met |
| D-skin_window_center_x_mm | Pod x mid-plane to the centre of the flat sensor window | F | Subassembly B1, B2, B3 | == -13 | -13 | met |
| D-controller_seat_x_mm | Clear x length of the controller cradle between its end stops | F | Subassembly B1, B2 | == 21.4 | 21.4 | met |
| D-controller_seat_y_mm | Clear y width of the controller cradle between its side stops | F | Subassembly B1, B2 | == 18.2 | 18.2 | met |
| D-battery_bay_length_mm | Clear long dimension of the protected-pack bay between end stops | F | Subassembly B1, B2 | == 25.4 | 25.4 | met |
| D-battery_bay_width_mm | Clear short dimension of the protected-pack bay between side stops | F | Subassembly B1, B2 | == 12.4 | 12.4 | met |
| D-usb_port_center_z_mm | Skin-side window face to the USB-C receptacle centreline on the +x end | F | Subassembly B1, B2, B3 | == 3.7 | 3.7 | met |
| D-pocket_clear_length_mm | Unstretched internal pocket length from closed +x seam to flap-end retention line | F | Subassembly B1, B3 | == 44 | 44 | met |
| D-pocket_clear_width_mm | Unstretched internal pocket width between its two sewn side seams | F | Subassembly B1, B3 | == 38 | 38 | met |
| D-pocket_flap_overlap_mm | Length of flap tucked into the integral sewn retaining channel along x when closed | F | Subassembly B1, B3 | == 8 | 8 | met |
| D-outer_window_center_x_mm | Pod x mid-plane to the centre of the outer ambient-compensation window | F | Subassembly B1, B2 | == 0 | 0 | met |
| D-seal_compression_mm | Free silicone sealing face to its closed groove/plug seat along the local compression direction | F | Subassembly B1 | == 0.2 | 0.2 | met |
| D-parts | Parts as specified (quantity, bounding dimensions): K02 measures 9.1 × 36 × 42 instead of 1.5 × 36 × 42 mm; K03 measures 10.5 × 33.6 × 40.8 instead of 2 × 33.6 × 39.6 mm; K04 measures 4.4 × 17.8 × 22.2 instead of 5 × 17.8 × 21 mm; K05 1 pcs instead of 2; K05 measures 9.4 × 23.5 × 32.1 instead of 1.6 × 10 × 10 mm; K06 measures 5 × 16.9 × 31.1 instead of 4 × 12 × 25 mm; K09 measures 2.6 × 2.6 × 6 instead of 1.4 × 1.4 × 6 mm; K10 measures 15.3 × 46 × 54 instead of 3.8 × 46 × 54 mm | W | System | – | – | violated |
| ERC | Circuit without defects: connections, voltages, currents, wires | F | System | – | – | met |
| SW | All software tests pass with the simulated device | F | System | – | – | met |

## Parameter

| Name | Meaning | Value | from | to | Unit |
|---|---|---|---|---|---|
| `pod_length` | Frozen closed pod x envelope, excluding textile | 42 | 42 | 42 | mm |
| `pod_width` | Frozen closed pod y envelope, excluding textile | 36 | 36 | 36 | mm |
| `pod_height` | Frozen skin-side window face to outer lid face | 12 | 12 | 12 | mm |
| `wall` | Minimum printed base and side thickness around the separate window seats | 1.2 | 1.2 | 1.4 | mm |
| `fit_clearance` | Clearance per side at printed locating and module-seat features | 0.2 | 0.2 | 0.3 | mm |
| `lid_thickness` | Outer lid thickness | 1.5 | 1.5 | 2 | mm |
| `seal_thickness` | Free moulded silicone gasket thickness before compression | 1 | 1 | 1.2 | mm |
| `seal_compression` | Designed closed-state compression of gasket and USB plug | 0.2 | 0.15 | 0.25 | mm |
| `battery_length` | Protected power-module long dimension, capped to preserve sensor clearance | 25 | 20 | 25 | mm |
| `sensor_board_size` | Square TMP117 flex-module plan size, unverified | 10 | 8 | 10 | mm |
| `fabric_thickness` | Single sock-fabric layer used at the sensing window and thermal model | 0.8 | 0.5 | 1.2 | mm |
| `window_thickness` | Anodised aluminium thermal-window thickness | 0.6 | 0.5 | 0.8 | mm |
| `edge_radius` | Minimum accessible exterior edge radius | 2 | 2 | 4 | mm |
| `heart_mark` | Motif on the lid | 0 | 0 | 1 |  |
| `heart_mark_width` | Width | 7 | 5 | 8 | mm |
| `heart_mark_depth` | Depth | 0.3 | 0.2 | 0.3 | mm |
| `heart_mark_motif` | Motif (1 heart, 2 star, 3 moon) | 1 | 1 | 3 |  |

## Main and interface dimensions

| Main dimension | Meaning | Value | Formula | Used by |
|---|---|---|---|---|
| `pod_length_mm` | Minimum to maximum exterior x face of the closed pod, excluding textile | 42 mm | pod_length | B1, B2, B3 |
| `pod_width_mm` | Minimum to maximum exterior y face of the closed pod, excluding textile | 36 mm | pod_width | B1, B2, B3 |
| `pod_height_mm` | Skin-side window face at z=0 to the highest exterior lid face | 12 mm | pod_height | B1, B2, B3 |
| `housing_wall_mm` | Thickness of the base side wall from exterior face to internal cavity face | 1.2 mm | wall | B1, B2 |
| `lid_fit_clearance_mm` | Radial clearance per side between lid locating lip and base recess | 0.2 mm | fit_clearance | B1, B2 |
| `skin_window_thickness_mm` | Skin-side exterior metal-window face to its interior thermal-pad contact face | 0.6 mm | window_thickness | B1, B2, B3 |
| `skin_window_center_x_mm` | Pod x mid-plane to the centre of the flat sensor window | -13 mm | -pod_length / 2 + 8 | B1, B2, B3 |
| `controller_seat_x_mm` | Clear x length of the controller cradle between its end stops | 21.4 mm | 21 + 2 * fit_clearance | B1, B2 |
| `controller_seat_y_mm` | Clear y width of the controller cradle between its side stops | 18.2 mm | 17.8 + 2 * fit_clearance | B1, B2 |
| `battery_bay_length_mm` | Clear long dimension of the protected-pack bay between end stops | 25.4 mm | battery_length + 2 * fit_clearance | B1, B2 |
| `battery_bay_width_mm` | Clear short dimension of the protected-pack bay between side stops | 12.4 mm | 12 + 2 * fit_clearance | B1, B2 |
| `usb_port_center_z_mm` | Skin-side window face to the USB-C receptacle centreline on the +x end | 3.7 mm | wall + 2.5 | B1, B2, B3 |
| `pocket_clear_length_mm` | Unstretched internal pocket length from closed +x seam to flap-end retention line | 44 mm | pod_length + 2 | B1, B3 |
| `pocket_clear_width_mm` | Unstretched internal pocket width between its two sewn side seams | 38 mm | pod_width + 2 | B1, B3 |
| `pocket_flap_overlap_mm` | Length of flap tucked into the integral sewn retaining channel along x when closed | 8 mm | fixed | B1, B3 |
| `outer_window_center_x_mm` | Pod x mid-plane to the centre of the outer ambient-compensation window | 0 mm | fixed | B1, B2 |
| `seal_compression_mm` | Free silicone sealing face to its closed groove/plug seat along the local compression direction | 0.2 mm | seal_compression | B1 |

## Assumptions

- The 42 x 36 x 12 mm envelope, 15 g limit and pocket arrangement come from the knowledge-base framework, not direct user dimensions.
- Each of the two TMP117 flex modules is assumed square and 1.6 mm high with an integral tail; sensor_board_size covers 8 to 10 mm. The second address 0x49 and both flex tails are unverified until procurement.
- K06 must be procured as one finished power module containing the nominal 3.7 V/100 mAh protected pack, series PPTC, thermal cut-off, leads and connector. It is 25 x 12 x 4 mm by default and 20 to 25 mm long; its protections, mass and dimensions require supplier evidence and measurement.
- Controller average 0.55 mA and peak 20 mA, plus 0.05 mA average and 2 mA peak for each of two sensors, are unverified design values at 10 s sampling, 2 s advertising and nominal 0 dBm. The virtual energy budget must be followed by finished-device current/runtime measurement.
- The 100 mA PPTC hold rating, 50 °C one-shot thermal cut-off, M1.4 screw stress area 1.15 mm², 20 N lid handling load and purchased-part densities/masses are unverified design assumptions.
- Anodised EN AW-6061 conductivity 167 W/(m K), thermal-pad conductivity 3 W/(m K), contact conductance 1000 W/(m² K), cotton 0.05 W/(m K), outside film coefficient 5 W/(m² K), total normal heat 3 mW and the FEM contacts/boundaries are unverified modelling assumptions. The outer sensor/window provides compensation only after the A-38 calibration matrix passes.
- The 31.7 mm small-parts cylinder diameter is explicitly unverified in the knowledge base. The virtual screen does not replace the correct physical gauge and accessible-component retention tests.
- The sock body and infant ankle are not dimensioned because no sourced size range is available. K10 is a simplified pocket/flap only; non-constriction and pressure require an instrumented physical-form trial before any child evaluation.
- The room station already exists in its own purchased case with a certified supply and is placed at least 1 m from the cot. It is excluded from the product BOM/circuit but included in software.
- The additive machine is assumed to offer PA12 SLS/MJF within 220 x 220 x 250 mm as stated in the knowledge base. Printing is external because the listed machine park has no internal 3D printer.
- All entries in machine_park.yaml are sample values (example: true); no real production workstation has been qualified.
- Default 28 °C and 36.5 °C thresholds, 15 min delays and contact heuristics are adjustable comfort assumptions, not sourced clinical limits. Absolute thresholds remain disabled unless ambient/fabric/contact calibration passes.
- The 48 °C/10 s fault-trial screening target and 100-cycle/3 mm textile-retention targets are engineering assumptions, not claims of compliance with a child-product standard.
- No manufacturer, price or newly researched standard designation is asserted; source identifiers [X], [T], [L], [N] and [F] refer to the links recorded in guidelines-baby-sock-sensor.md.

## Notes

- The knowledge base narrows the user's notification goal for safety: the product reports a persistently cool foot and asks for a chest/neck check; it must not diagnose that the baby is too cold.
- FDA warning [F] in guidelines-baby-sock-sensor.md is carried into the product definition: false alarms, missed events, burns, skin reactions and false reassurance remain possible; this device does not prevent sudden infant death.
- Normal-operation thermal FEM is not a charger, short-circuit or battery-fault qualification. Independent pack/PPTC/thermal protection and separate physical fault testing remain necessary.
- Virtual small-parts, mass, clearance and interference checks do not prove screw pull-out, seam retention, print porosity, sweat/saliva ingress, textile comfort, skin reaction or real radio range.
- The 100 mA charger option on the controller is forbidden; only the default 50 mA configuration is compatible with the 0.5 C requirement for a 100 mAh pack.
- No conflict with an applicable project rule was found because rules.json contains no design rules; no parts library was available at /parts.
- E08 125 mA electronic overcurrent cut-off added while designing the circuit: Independent review found that the 100 mA-hold PPTC and pack-only 50 °C cut-off do not interrupt a 100–200 mA fault within 10 s; K06 needs an additional fast hardware overcurrent cut-off.
- E09 45 °C pack/controller thermal cut-off added while designing the circuit: Independent review found the existing pack-only 50 °C cut-off too high and not thermally coupled to the controller; K06 needs an additional 45 °C hardware cut-off coupled to both heat sources.

## Made parts

The machine park still contains sample values. Workstations and times are therefore only an illustration.

### K01 Housing base with window seat

- Quantity: 1
- Material: PA12
- Dimensions: Bounding dimensions 42 × 36 × 9.7
- Mass per piece: 0.0042 kg
- 3D printing: Subcontracting (EXTERNAL)
- Inspection: Inspection station (CHECK-1)

### K02 Screwed housing lid

- Quantity: 1
- Material: PA12
- Dimensions: Bounding dimensions 42 × 36 × 9.1
- Mass per piece: 0.0031 kg
- 3D printing: Subcontracting (EXTERNAL)
- Inspection: Inspection station (CHECK-1)

### K03 Captive gasket and USB plug

- Quantity: 1
- Material: Silicone
- Dimensions: Bounding dimensions 40.8 × 33.6 × 10.5
- Mass per piece: 0.0003 kg
- Injection moulding: Subcontracting (EXTERNAL)
- Inspection: Inspection station (CHECK-1)

### K07 Anodised aluminium thermal window

- Quantity: 2
- Material: EN AW-6061, anodised
- Dimensions: Bounding dimensions 8 × 8 × 0.6
- Mass per piece: 0.0001 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)
- Coating: Subcontracting (EXTERNAL)
- Inspection: Inspection station (CHECK-1)

## Purchased parts

| Part | Description | Article number | Qty | Material |
|---|---|---|---|---|
| K04 | BLE controller with 50 mA charger | – | 1 | FR4 electronic assembly |
| K05 | TMP117 flex sensor module | – | 1 | Flex electronic assembly with integral tail |
| K06 | Protected 100 mAh power module | – | 1 | LiPo pack, PCM, PPTC, thermal cut-off and leads |
| K08 | Electrically insulating thermal pad | – | 2 | Silicone thermal interface sheet |
| K09 | M1.4 x 6 lid screw | – | 4 | Stainless steel 1.4301 |
| K10 | Sewn sock pocket and flap | – | 1 | Cotton/elastane knit |
