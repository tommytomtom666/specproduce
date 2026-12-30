# Octopus night light with baby monitor

Generated automatically from version 1. Please make changes to the design, not in this file.

Battery-powered night light in the shape of an octopus with camera and microphone, which stands on a shelf at least 1 m from the cot

## Requirements

| No. | Requirement | Type | Level | Target | Actual | Result |
|---|---|---|---|---|---|---|
| A-01 | Looks like a cute octopus: round head, two eyes, smiling mouth, eight arms with curled tips | F | System | – | – | check visually |
| A-02 | Eight arms | F | Part K01 | == 8 | 8 | met |
| A-03 | Raspberry Pi, camera, microphone and rechargeable battery are inside, together with switch, charging port and light board | F | System | – | – | check visually |
| A-04 | Runtime at least 10 h with light, infrared and camera on, new battery | M | System | >= 10 | 11.04 | met |
| A-05 | Current peak stays below the 2.5 A output of the battery pack | F | Subassembly B2 | <= 2.5 | 1.67 | met |
| A-06 | Battery at most 45 °C in operation at 25 °C room temperature | F | Subassembly B2 | <= 45 | 43.79 | met |
| A-07 | Outer surface at most 40 °C in operation at 25 °C room temperature | F | System | <= 40 | 39.47 | met |
| A-08 | Hand calculation confirms the battery temperature in operation | F | Subassembly B2 | <= 45 | 38.6 | met |
| A-09 | Battery at most 45 °C while charging with the device switched off | F | Subassembly B2 | <= 45 | 41.36 | met |
| A-10 | When completely covered, the device cools down after the shutdown by the software | F | System | <= 45 | 30.61 | met |
| A-11 | Camera at most 50 °C in its closed module | F | Subassembly B5 | <= 50 | 48.42 | met |
| A-12 | Air inlets in the floor at least 1000 mm² in total | M | Part K01 | >= 1000 | 1597 | met |
| A-13 | Air outlets under the head overhang at least 1000 mm² in total | M | Part K01 | >= 1000 | 1822 | met |
| A-14 | Ventilation slots too narrow for a child's finger | F | Part K01 | <= 3 | 3 | met |
| A-15 | A fabric on top cannot close all ventilation openings | F | System | – | – | check visually |
| A-16 | Stands firmly: static tipping angle at least 30 degrees | M | System | >= 30 | 57.24 | met |
| A-17 | Tips only at a horizontal force of at least 2 N at the top of the head | M | System | >= 2 | 3.644 | met |
| A-18 | All eight feet touch the shelf | F | Subassembly B1 | <= 0.1 | 0 | met |
| A-19 | Arm carries 50 N at the tip, vertically or sideways, with safety 4 against yielding | M | Part K01 | >= 4 | 4.38 | met |
| A-20 | Arm gives way by at most 1 mm at 50 N | M | Part K01 | <= 1 | 0.8244 | met |
| A-21 | Camera sees the whole width of a 1200 x 600 mm mattress from 1 m | F | System | >= 5 | 22.45 | met |
| A-22 | Camera sees the whole depth of a 1200 x 600 mm mattress from 1 m | F | System | >= 5 | 17.54 | met |
| A-23 | Shelf edge does not hide the mattress when the front arms stand up to 50 mm behind it | M | System | >= 50 | 125.2 | met |
| A-24 | Camera has a captive mechanical cover that closes the lens completely and leaves the view free when open | F | Subassembly B5 | – | – | met |
| A-25 | No light from the head reaches the camera | F | Subassembly B5 | – | – | check visually |
| A-26 | Infrared light on the mattress at least 5 mW/m² | M | Subassembly B5 | >= 5 | 5.253 | met |
| A-27 | Baby is recognisable in the night picture and audible | F | System | – | – | physical test needed |
| A-28 | Head glows evenly, no LED is directly visible | F | Subassembly B4 | – | – | check visually |
| A-29 | Warm white or amber light, dimmable | F | Subassembly B4 | – | – | met |
| A-30 | Eyes, mouth and camera slider are held from inside by an overlap of at least 1.5 mm | F | System | >= 1.5 | 1.7 | met |
| A-31 | Device only opens with a tool, the four head screws stay captive | F | System | – | – | check visually |
| A-32 | Outer edges of the printed parts rounded with at least 2 mm | F | System | >= 2 | 2 | met |
| A-33 | No finger trap between the arms | F | Part K01 | >= 14 | 16.09 | met |
| A-34 | Every printed part fits the build volume of 220 x 220 x 250 mm with 5 mm of space on each side | F | System | >= 5 | 23.84 | met |
| A-35 | Printed walls at least 2 mm thick | F | System | >= 2 | 2 | met |
| A-36 | Every printed part has one flat print face | F | System | >= 150 | 283.5 | met |
| A-37 | Few supports: only the crown inside the head needs them | W | System | – | – | check visually |
| A-38 | Clearance between joined printed parts 0.3 mm | F | System | >= 0.3 | 0.3 | met |
| A-39 | At most 200 mm across the arms | F | System | <= 200 | 190.7 | met |
| A-40 | At least 160 mm across the arms | F | System | >= 160 | 190.7 | met |
| A-41 | At least 150 mm high | F | System | >= 150 | 165 | met |
| A-42 | At most 200 mm high | F | System | <= 200 | 165 | met |
| A-43 | Mass below 1 kg | F | System | <= 1 | 0.8469 | met |
| A-44 | Parts do not interfere | F | System | <= 1 | 0.01 | met |
| A-45 | Largest and smallest permissible battery pack fit | F | Subassembly B2 | – | – | met |
| A-46 | At least 15 mm of space for the angled plug at the battery pack | F | Subassembly B2 | >= 15 | 17.85 | met |
| A-47 | Switch and charging port are accessible at the back between two arms | F | Subassembly B2 | >= 20 | 42.93 | met |
| A-48 | Camera screws can be reached with a short tool through the head opening | F | Subassembly B5 | >= 60 | 122.5 | met |
| A-49 | Head screws hold a pull of 100 N on the head with safety 3 | M | System | >= 3 | 10 | met |
| A-50 | Battery straps hold the pack at 10 g with safety 3 | M | Subassembly B2 | >= 3 | 13.62 | met |
| A-51 | Deck, bezel and foot screws hold with safety 3 | M | System | >= 3 | 4 | met |
| A-52 | Safety notes are readable on the device | F | Part K01 | – | – | check visually |
| A-53 | Sound openings in front of the microphone, at most 2 mm wide | F | Part K13 | <= 2 | 1.5 | met |
| A-54 | Temperature sensor on the battery pack triggers alarm and shutdown | F | Subassembly B2 | – | – | check visually |
| A-55 | Survives a fall from the shelf without releasing the battery | W | System | – | – | physical test needed |
| A-56 | Charging is limited by hardware: no charging during operation, at most 1.5 A, a thermal cut-out in the output line and one in the charging line | F | Subassembly B2 | – | – | met |
| A-57 | App raises an alarm when the stream stops, the battery runs low or the battery gets too warm | F | System | – | – | met |
| A-58 | Measured runtime and temperatures confirm the calculation | F | System | – | – | physical test needed |
| A-59 | Raspberry Pi processor at most 75 °C in operation | F | Subassembly B4 | <= 75 | 66.82 | met |
| A-60 | A light at the back shows whether the battery is charging or full | F | Subassembly B2 | – | – | check visually |
| A-61 | Camera module fits at both ends of its height range | F | Subassembly B5 | – | – | met |
| A-62 | The battery stops the device at 50 °C, also without network and camera | F | System | – | – | met |
| A-63 | The 5 V supply keeps at least 20 % reserve at peak load | F | Subassembly B2 | >= 20 | 34.4 | met |
| A-64 | The currents of the circuit give at least 10 h of running time | M | System | >= 10 | 11 | met |
| A-65 | Nobody without the password sees picture, hears sound or changes anything | F | System | – | – | met |
| A-66 | Light is warm and does not flicker, picture and sound arrive on the phone | F | System | – | – | physical test needed |
| A-67 | The program comes back by itself after a power cut or crash | F | System | – | – | physical test needed |
| D-joint_z | From the shelf to the joint: underside of the head bosses and top of the deck | F | Subassembly B1, B3, B4 | == 58 | 58 | met |
| D-screw_pitch_x | Centre to centre of the head screws in x, equal in base body, deck and head | F | Subassembly B1, B3, B4 | == 41 | 41 | met |
| D-screw_pitch_y | Centre to centre of the head screws in y, equal in base body, deck and head | F | Subassembly B1, B3, B4 | == 100 | 100 | met |
| D-deck_screw_pitch_x | Centre to centre of the deck screws in x, equal in deck and head | F | Subassembly B3, B4 | == 100 | 100 | met |
| D-deck_screw_pitch_y | Centre to centre of the deck screws in y, equal in deck and head | F | Subassembly B3, B4 | == 41 | 41 | met |
| D-base_inner_d | Clear inner diameter of the base body at the joint | F | Subassembly B1, B2, B4 | == 126 | 126 | met |
| D-deck_outer_d | Outer diameter of the deck, 0.3 mm of clearance per side in the base body | F | Subassembly B1, B4 | == 125.4 | 125.4 | met |
| D-battery_seat_z | From the shelf to the top of the floor ribs on which the pack lies: foot 3, floor wall_body, rib 3 | F | Subassembly B1, B2 | == 9 | 9 | met |
| D-strap_post_pitch_x | Centre to centre of the strap posts in x | F | Subassembly B1, B2 | == 60 | 60 | met |
| D-strap_post_pitch_y | Centre to centre of the strap posts in y | F | Subassembly B1, B2 | == 76 | 76 | met |
| D-pi_strap_gap | Vertical distance from the top of the straps to the lowest component of the Raspberry Pi | F | Subassembly B2, B4 | == 6.6 | 6.6 | met |
| D-port_axis_z | From the shelf to the centre of the charging port | F | Subassembly B1, B2 | == 18 | 18 | met |
| D-switch_axis_z | From the shelf to the centre of the switch | F | Subassembly B1, B2 | == 40 | 40 | met |
| D-camera_axis_z | From the shelf to the centre of the lens front | F | Subassembly B3, B5 | == 86 | 86 | met |
| D-camera_lens_r | Horizontal distance from the vertical head axis to the centre of the lens front, measured in -y | F | Subassembly B3, B5 | == 68 | 68 | met |
| D-mouth_axis_z | From the shelf to the centre of the mouth opening, keeps mouth and microphone above the camera hood | F | Subassembly B3, B5 | == 118 | 118 | met |
| D-camera_opening_w | Clear width of the opening in the head shell for the camera module | F | Subassembly B3, B5 | == 60 | 60 | met |
| D-ribbon_slot_y | Distance from the vertical head axis to the centre of the ribbon slot in the deck, measured in -y | F | Subassembly B4, B5 | == 40 | 40 | met |
| D-foot_circle_d | Diameter of the circle through the centres of the eight feet | F | Subassembly B1 | == 174 | 174 | met |
| D-parts | Parts as specified (quantity, bounding dimensions) | W | System | – | – | met |
| ERC | Circuit without defects: connections, voltages, currents, wires | F | System | – | – | met |
| SW | All software tests pass with the simulated device | F | System | – | – | met |

## Parameter

| Name | Meaning | Value | from | to | Unit |
|---|---|---|---|---|---|
| `arm_span` | Diameter of the circle around the arm tips | 200 | 190 | 205 | mm |
| `arm_w` | Width of an arm | 18 | 18 | 20 | mm |
| `curl_d` | Diameter of the rolled-up arm tip before its flat underside is cut | 26 | 26 | 30 | mm |
| `neck_d` | Outer diameter of the base body and of the head rim at the joint | 132 | 130 | 134 | mm |
| `head_d` | Largest outer diameter of the head | 148 | 144 | 152 | mm |
| `total_h` | Total height from the shelf to the top of the head | 165 | 162 | 180 | mm |
| `split_z` | Height of the joint between base body and head above the shelf | 58 | 56 | 58 | mm |
| `wall_body` | Wall and floor thickness of the base body | 3 | 2.6 | 3 | mm |
| `wall_head` | Wall thickness of the translucent head | 2.4 | 2 | 2.8 | mm |
| `batt_l` | Length of the battery pack along x | 94 | 85 | 96 | mm |
| `batt_w` | Width of the battery pack along y | 62 | 55 | 66 | mm |
| `batt_h` | Height of the battery pack | 24 | 20 | 26 | mm |
| `batt_ah` | Capacity of the battery pack at 3.7 V | 10 | 9.5 | 12 | Ah |
| `cam_z` | Height of the camera axis at the lens above the shelf | 86 | 85 | 88 | mm |
| `cam_tilt` | Downward tilt of the camera | 15 | 10 | 20 | ° |
| `cam_hole_x` | Hole distance of the camera board across, unverified | 21 | 20 | 22 | mm |
| `cam_hole_z` | Hole distance of the camera board in height, unverified | 12.5 | 12 | 13.5 | mm |
| `shutter_open` | Position of the camera slider: 1 open, 0 closed | 1 | 0 | 1 | - |
| `pi_hole_l` | Hole distance of the Raspberry Pi lengthwise, unverified | 58 | 57 | 59 | mm |
| `pi_hole_w` | Hole distance of the Raspberry Pi crosswise, unverified | 23 | 22 | 24 | mm |
| `led_board_d` | Diameter of the light board, unverified | 50 | 40 | 54 | mm |
| `mic_w` | Width of the microphone board, unverified | 16 | 12 | 20 | mm |
| `mic_h` | Height of the microphone board, unverified | 13 | 10 | 14 | mm |
| `switch_w` | Width of the switch cut-out, unverified | 19 | 12 | 20 | mm |
| `switch_h` | Height of the switch cut-out, unverified | 13 | 10 | 14 | mm |
| `port_w` | Width of the charging port cut-out, unverified | 14 | 9 | 16 | mm |
| `port_h` | Height of the charging port cut-out, unverified | 8 | 4 | 9 | mm |
| `p_pi` | Average power of the Raspberry Pi with WiFi | 1.5 | 1 | 1.7 | W |
| `p_stream` | Additional power for camera and video stream, unverified | 0.7 | 0.4 | 0.9 | W |
| `p_light` | Power of the warm LEDs in night operation | 0.3 | 0 | 0.5 | W |
| `p_ir` | Power of the infrared LEDs including series resistor | 0.3 | 0 | 0.4 | W |
| `p_mic` | Power of microphone and temperature sensor | 0.05 | 0 | 0.1 | W |
| `charge_power` | Charging power, 5 V with at most 1.5 A | 7.5 | 5 | 7.5 | W |
| `cot_distance` | Horizontal distance from the camera to the near mattress edge | 1000 | 1000 | 1200 | mm |
| `mount_drop` | Height of the camera above the mattress | 600 | 300 | 750 | mm |

## Main and interface dimensions

| Main dimension | Meaning | Value | Formula | Used by |
|---|---|---|---|---|
| `joint_z` | From the shelf to the joint: underside of the head bosses and top of the deck | 58 mm | split_z | B1, B3, B4 |
| `screw_pitch_x` | Centre to centre of the head screws in x, equal in base body, deck and head | 41 mm | fixed | B1, B3, B4 |
| `screw_pitch_y` | Centre to centre of the head screws in y, equal in base body, deck and head | 100 mm | fixed | B1, B3, B4 |
| `deck_screw_pitch_x` | Centre to centre of the deck screws in x, equal in deck and head | 100 mm | fixed | B3, B4 |
| `deck_screw_pitch_y` | Centre to centre of the deck screws in y, equal in deck and head | 41 mm | fixed | B3, B4 |
| `base_inner_d` | Clear inner diameter of the base body at the joint | 126 mm | neck_d - 2 * wall_body | B1, B2, B4 |
| `deck_outer_d` | Outer diameter of the deck, 0.3 mm of clearance per side in the base body | 125.4 mm | neck_d - 2 * wall_body - 0.6 | B1, B4 |
| `battery_seat_z` | From the shelf to the top of the floor ribs on which the pack lies: foot 3, floor wall_body, rib 3 | 9 mm | wall_body + 6 | B1, B2 |
| `strap_post_pitch_x` | Centre to centre of the strap posts in x | 60 mm | fixed | B1, B2 |
| `strap_post_pitch_y` | Centre to centre of the strap posts in y | 76 mm | batt_w + 14 | B1, B2 |
| `pi_strap_gap` | Vertical distance from the top of the straps to the lowest component of the Raspberry Pi | 6.6 mm | split_z - batt_h - wall_body - 24.4 | B2, B4 |
| `port_axis_z` | From the shelf to the centre of the charging port | 18 mm | fixed | B1, B2 |
| `switch_axis_z` | From the shelf to the centre of the switch | 40 mm | fixed | B1, B2 |
| `camera_axis_z` | From the shelf to the centre of the lens front | 86 mm | cam_z | B3, B5 |
| `camera_lens_r` | Horizontal distance from the vertical head axis to the centre of the lens front, measured in -y | 68 mm | head_d / 2 - 6 | B3, B5 |
| `mouth_axis_z` | From the shelf to the centre of the mouth opening, keeps mouth and microphone above the camera hood | 118 mm | cam_z + 32 | B3, B5 |
| `camera_opening_w` | Clear width of the opening in the head shell for the camera module | 60 mm | fixed | B3, B5 |
| `ribbon_slot_y` | Distance from the vertical head axis to the centre of the ribbon slot in the deck, measured in -y | 40 mm | fixed | B4, B5 |
| `foot_circle_d` | Diameter of the circle through the centres of the eight feet | 174 mm | arm_span - curl_d | B1 |

## Assumptions

- Everything in the framework of guidelines-night-light.md except octopus shape, baby night light, battery, Raspberry Pi, camera, microphone and 3D printing is assumed, not specified by the user.
- The device stands on a shelf 1 m from the cot, the camera is 600 mm above the mattress and the long side of the mattress faces the device.
- Infrared light and a camera without infrared filter are needed because the dimmed night light does not light the cot reliably from 1 m.
- Night operation: light 0.3 W, infrared 0.3 W, Raspberry Pi with WiFi 1.5 W, camera and stream 0.7 W, microphone and sensor 0.05 W.
- 85 % of the nominal battery energy reaches the 5 V side. The pack delivers at least 2.5 A, does not switch off at 0.5 A and starts when the switch is closed.
- Pack size 94 x 62 x 24 mm and mass about 190 g are assumed for 10 Ah.
- Hole positions of Raspberry Pi (58 x 23 mm) and camera (21 x 12.5 mm) and the sizes of microphone, light board, switch and charging port are unverified and set as parameters.
- PETG: density 1270 kg/m³, yield strength 45 MPa, thermal conductivity 0.2 W/(mK), unverified.
- Pull-out force per heat-set insert: M3 250 N, M2.5 150 N, thread-forming 3 mm screw 200 N, unverified.
- Heat transfer coefficients: outside 9, inside 6 W/(m²K). 0.4 W of the stream power arises in the Raspberry Pi and 0.3 W in the camera, unverified. The two infrared LEDs radiate about 30 mW each in a cone of ±35 degrees, unverified.
- Permissible temperatures: camera 50 °C, Raspberry Pi processor 75 °C, battery pack 60 °C while discharging, unverified. The battery target of 45 °C still applies in normal operation.
- Loads assumed: 50 N on one arm, 100 N pull on the head, 50 N pull on bezel or foot, 10 g on the battery.
- Openings between arms from 14 mm count as no finger trap, slots up to 3 mm as too narrow for a finger, unverified.
- Light is dimmed from the app. The switch has two positions: operation, or off and charging.
- The machine park contains sample values. It lists 3D printing only as subcontracting without a build volume, so the build volume from the knowledge base applies.
- The pack takes 1.5 A when D+ and D- are joined in the plug and puts out 5 V at up to 2.5 A, unverified.
- Polymer fuse with 2.5 A at 23 °C holds about 1.9 A at 50 °C, unverified.

## Notes

- Runtime falls with ageing: below about 91 % of the original capacity, 10 h are no longer reached. At 80 % it is about 8.8 h. Then dim the light or replace the pack.
- Limits of the power parameters hold for one change at a time. If several are raised together, the sum must stay below 3.14 W, otherwise A-04 fails. At cot_distance above about 1050 mm the infrared target A-26 needs more power or a narrower beam.
- Consumables without a component number: foam tape for the light seals, small dots of glue at eyes and mouth. A 5 V charger with USB-C cable is needed but not included.
- The project folder has no parts library. All purchased parts are described neutrally and must be checked against data sheets before printing.
- The rulebook /rules.json contains no rules. Proposal: if batt_h exceeds 26 mm, raise split_z by the same amount. If p_pi + p_stream exceeds 2.5 W, enlarge the heat spreader and recalculate the vents.
- The camera slider is 1.5 mm thick, thinner than the 2 mm wall of the knowledge base. Every additional millimetre in front of the lens needs a larger opening. It is guided on both long sides.
- Under a blanket with the device running, the hand calculation gives about 62 °C at the battery. The software warns at 47 °C and shuts down at 50 °C. Independently, the thermal cut-outs open at 55 °C, also while charging. The pack needs its own temperature protection as well.
- The software must run from a write-protected file system, because the switch cuts the power without a shutdown.
- The power board limits charging to 1.5 A, because at 10 W the battery would reach about 47 °C. A full charge takes about 6 h. Without the changeover switch, charging during operation would exceed the battery target.
- Electrical safety, radio, battery and optical radiation have not been tested against standards. The design is for personal use and does not replace supervision of the baby.
- Printed parts are calculated as solid. With partial infill the device becomes lighter, the arms should be printed with at least four perimeters.
- K43 Foam strip 1 mm, self-adhesive added while designing: The analysis puts 1 mm of soft foam under each strap, but no component existed. Without it the straps leave 1 mm of air and the pack is loose.
- K44 Foam ring, microphone, 7 x 4 mm added while designing: The analysis seals the microphone against the mouth with a foam ring, but the parts list has none. Without it the microphone picks up noise from inside the head.
- The agents of the app worked out concept, coarse model, base body, power supply and head until the OpenRouter credit was used up. Claude finished electronics deck, camera module, face, arms and final assembly in the project thread. No independent review agent has seen the finished model.
- The heat case names the hottest spot of the pack fem_heat_t_inner_min_c and the housing fem_heat_t_outer_max_c, because the solver has fixed names for its results. The film coefficients and the vent flow are estimates, trial A-58 decides.
- The two recesses in each eye are filled with white acrylic paint. Cheeks (K45) and eyes are flush, held by a flange inside.
- The standard size was checked for closed print meshes. At some limits of the parameters (for example neck_d 130 or 134, head_d 152, total_h 180, split_z 56) the solid of the camera hood K27 is valid, but its mesh has gaps. Repair the print file there or check it in the slicer.
- K34 grew from 1 mm to 4 mm: a DS18B20 in its usual housing does not fit under the strap. It now lies beside the thermal cut-outs on the pack.
- The alarm of the page only works while the page is open and the screen of the phone is on. It does not replace a certified baby monitor.
- Circuit and software were checked on paper and with a simulated device, not on real hardware.

## Made parts

The machine park still contains sample values. Workstations and times are therefore only an illustration.

### K01 Base body with eight arms

- Quantity: 1
- Material: PETG, coral
- Dimensions: Bounding dimensions 190.7 × 172.3 × 55
- Mass per piece: 0.2568 kg
- 3D printing: Subcontracting (EXTERNAL)

### K08 Battery strap

- Quantity: 2
- Material: PETG, white
- Dimensions: Bounding dimensions 86 × 20 × 4
- Mass per piece: 0.00815 kg
- 3D printing: Subcontracting (EXTERNAL)

### K12 Head shell

- Quantity: 1
- Material: PETG, translucent white
- Dimensions: Bounding dimensions 148 × 147.5 × 107
- Mass per piece: 0.1508 kg
- 3D printing: Subcontracting (EXTERNAL)

### K13 Mouth with sound holes

- Quantity: 1
- Material: PETG, black
- Dimensions: Bounding dimensions 36.9 × 16.2 × 13.2
- Mass per piece: 0.0045 kg
- 3D printing: Subcontracting (EXTERNAL)

### K14 Eye

- Quantity: 2
- Material: PETG, black
- Dimensions: Bounding dimensions 24.5 × 24.4 × 20.6
- Mass per piece: 0.0035 kg
- 3D printing: Subcontracting (EXTERNAL)

### K17 Deck

- Quantity: 1
- Material: PETG, white opaque
- Dimensions: Bounding dimensions 125.4 × 125.4 × 8
- Mass per piece: 0.0488 kg
- 3D printing: Subcontracting (EXTERNAL)

### K20 Inner diffuser

- Quantity: 1
- Material: PETG, translucent white
- Dimensions: Bounding dimensions 70 × 70 × 22
- Mass per piece: 0.0162 kg
- 3D printing: Subcontracting (EXTERNAL)

### K23 Camera bezel

- Quantity: 1
- Material: PETG, white
- Dimensions: Bounding dimensions 68 × 34.7 × 15.1
- Mass per piece: 0.01 kg
- 3D printing: Subcontracting (EXTERNAL)

### K24 Camera slider

- Quantity: 1
- Material: PETG, coral
- Dimensions: Bounding dimensions 23.6 × 23 × 10.3
- Mass per piece: 0.0012 kg
- 3D printing: Subcontracting (EXTERNAL)

### K27 Camera hood

- Quantity: 1
- Material: PETG, black
- Dimensions: Bounding dimensions 68 × 38.7 × 25.2
- Mass per piece: 0.014 kg
- 3D printing: Subcontracting (EXTERNAL)

### K38 Heat spreader

- Quantity: 1
- Material: EN AW-5754
- Dimensions: Plate 1.5 mm, blank 84 × 80
- Mass per piece: 0.0265 kg
- Laser cutting: Flatbed laser 4 kW (LASER-1)

### K45 Cheek

- Quantity: 2
- Material: PETG, coral
- Dimensions: Bounding dimensions 18.9 × 15.9 × 14.7
- Mass per piece: 0.00135 kg
- 3D printing: Subcontracting (EXTERNAL)

## Purchased parts

| Part | Description | Article number | Qty | Material |
|---|---|---|---|---|
| K02 | Rubber foot, screw-on | – | 8 | Rubber |
| K03 | Foot screw 3 x 10, thread-forming | – | 8 | Stainless steel A2 |
| K04 | Heat-set insert M3, battery straps | – | 4 | Brass |
| K05 | Head screw M3 x 16 | – | 4 | Stainless steel A2 |
| K06 | Retaining washer M3 | – | 4 | Polyamide |
| K07 | Battery pack 10 Ah, 5 V output | – | 1 | Lithium-ion pack, mixed |
| K09 | Strap screw M3 x 10 | – | 4 | Stainless steel A2 |
| K10 | Changeover switch, two poles, 3 A | – | 1 | Plastic, copper |
| K11 | USB-C charging port with lead | – | 1 | Plastic, copper |
| K15 | Microphone board, digital | – | 1 | Printed circuit board |
| K16 | Heat-set insert M3, head | – | 8 | Brass |
| K18 | Raspberry Pi Zero 2 W | – | 1 | Printed circuit board |
| K19 | Light board with LED ring | – | 1 | Printed circuit board |
| K21 | Deck screw M3 x 8 | – | 4 | Stainless steel A2 |
| K22 | Light screw M2.5 x 8, thread-forming | – | 3 | Stainless steel A2 |
| K25 | Clear pane 46 x 25 x 2 | – | 1 | PMMA, clear |
| K26 | Camera Module 3 Wide NoIR | – | 1 | Printed circuit board |
| K28 | Infrared LED 5 mm | – | 2 | Epoxy, copper |
| K29 | Heat-set insert M2.5 | – | 4 | Brass |
| K30 | Bezel screw M2.5 x 10 | – | 4 | Stainless steel A2 |
| K31 | Camera screw M2 x 6, thread-forming | – | 6 | Stainless steel A2 |
| K32 | Camera ribbon 22 to 15 pins, 150 mm | – | 1 | Polyimide, copper |
| K33 | Cable set with fuse, plugs, connectors | – | 1 | Copper, PVC |
| K34 | Temperature sensor DS18B20 | – | 1 | Plastic, copper |
| K35 | Power board, 1.5 A charge limit | – | 1 | Printed circuit board |
| K36 | Thermal cut-out 55 °C, self-resetting | – | 2 | Plastic, copper |
| K37 | Charge indicator LED 3 mm | – | 1 | Epoxy, copper |
| K39 | Spacer sleeve M2.5 x 3.5 | – | 4 | Polyamide |
| K40 | Pi screw M2.5 x 12, thread-forming | – | 4 | Stainless steel A2 |
| K41 | Thermal pad 3.5 mm | – | 1 | Silicone, filled |
| K42 | Memory card microSD | – | 1 | Plastic |
| K43 | Foam strip 1 mm, self-adhesive | – | 2 | EPDM foam, soft |
| K44 | Foam ring, microphone, 7 x 4 mm | – | 1 | PU foam, self-adhesive |
