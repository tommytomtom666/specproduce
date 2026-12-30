# Octopus night light with baby monitor

## Task

**Problem.** Parents want a gentle light in the baby's room and want to see and hear the baby from another room. A cable near the cot is a hazard, and a technical-looking camera does not suit a nursery.

**Goal.** A cute, softly glowing octopus runs through the night on its battery and sends picture and sound of the cot into the home network.

**Scope.** Complete assembly with printed parts, purchased electronics, screws, battery compartment, camera window, sound openings, diffuser, switch and charging port. Circuit and software are included, see below. Approval tests are not. The device stands on a shelf at least 1 m from the cot. It is not a toy.

The user specified the octopus shape, the glowing head with a smiling face, eight curled arms, Raspberry Pi, camera, microphone, battery and 3D printing. Dimensions, runtime and temperature limits come from the knowledge base and are assumptions there too.

## Use

| Step | What the person does | What it needs |
|---|---|---|
| Set up | Places the octopus on the shelf, face to the cot, front arms at most 50 mm behind the shelf edge | Eight rubber feet, camera above the arms, distance marking on the underside |
| Commission | Connects the device to the WiFi and checks the picture | Accessible switch, memory card in the Pi (reached by removing the base body) |
| Switch on daily | Presses the switch at the back and moves the slider to the side | Changeover switch, coral slider with grip ridge |
| Use at night | Watches the picture, listens, dims the light in the app | Wide-angle camera, infrared light, microphone, dimmable LEDs |
| Switch off | Closes the slider and presses the switch | Slider visible in both positions, so everyone sees whether the camera is covered |
| Charge by day | Switches off, plugs in the cable at the back, sees when the battery is full | USB-C port between two arms, about 32 mm of space, charge indicator, hardware limit of 1.5 A |
| Clean | Wipes with a slightly damp cloth | Smooth shell, rounded edges, slots only below the overhang and in the floor |
| Carry | Holds the head with both hands | Head joint for 100 N |
| Replace the battery | Loosens four screws from below, lifts off the head, unplugs one connector, removes two straps | Captive screws, 150 mm of cable slack, straps with M3 screws |
| Service the electronics | Loosens four deck screws and swings the deck out of the head | Deck screws accessible from below, slack in the ribbon |
| Service the camera | Loosens four screws inside the head with a short tool | Opening of about 127 mm, at least 60 mm of tool space |
| Deal with overheating | Receives an alarm, uncovers the device | Temperature sensor on the pack, shutdown at 50 °C, thermal cut-outs at 55 °C |
| Dismantle | Separates battery, electronics and PETG | Only screws, small dots of glue at eyes and mouth |

This walk-through added parts that the task does not mention: infrared LEDs, a camera slider, a temperature sensor, thermal cut-outs, a charge indicator and a plug connector between base and head.

## Requirements

{{requirements}}

## Black box

**Overall function:** light up the room and monitor the baby.

| | Input | Output |
|---|---|---|
| Energy | Charging current 5 V, up to 7.5 W | Soft light, infrared light, about 3.35 W of heat |
| Material | Cool room air | Warm air |
| Signal | Picture and sound from the cot, switch, slider, dimming command | Video and sound stream, temperature alarm |
| Disturbances | Blanket over the device, knock, drop, weak WiFi, ageing battery | Stray light in the camera must be avoided |

## Function structure

The switch connects the battery either to the consumers or to the charging port, never to both. The Pi processes picture and sound, controls the light and monitors the battery temperature. The housing carries everything and leads the heat away.

```mermaid
flowchart LR
  L["Take in and limit charging current"] --> S["Switch: operate or charge"]
  S --> B["Store energy"]
  B --> S
  S --> P["Process and send"]
  P --> H["Create light"]
  H --> D["Diffuse light"]
  S --> I["Create infrared light"]
  I --> C["Capture picture"]
  V["Cover camera"] --> C
  C --> P
  M["Capture sound"] --> P
  T["Measure battery temperature"] --> P
  P --> N["Stream in home network"]
  P --> W["Remove heat"]
  B --> W
```

## Solution variants

**A: Horizontal split, electronics in the head.** The base body with arms carries the battery. A deck closes the glowing dome from below, with the light on top and the Pi underneath. The camera sits in a light-tight module in the head.
- Advantages: high camera, battery in the cool inlet air, few joints, one connector.
- Disadvantages: the camera module shades part of the head, the crown needs support inside.

**B: Front and back shell.** The octopus is split vertically, battery and Pi stand upright in the middle, the arms are screwed on.
- Advantages: everything is exposed when open, good access.
- Disadvantages: shadows in the head, battery next to the Pi, long seam, eight more joints.

**C: Base with tower, head as lampshade.** All electronics and the camera sit in the base. The empty head is a swappable diffuser.
- Advantages: best glow, head without cables.
- Disadvantages: camera only about 40 mm high, so arms and shelf edge restrict the view. The base becomes crowded.

## Evaluation

{{evaluation}}

The points come from an independent reviewer who did not know a preferred variant. The order stays the same when the weights change by 20 %. If C scored 3 for both function and heat, it would draw level with A.

**Decision: variant A.** The camera height settles it: from 40 mm the shelf edge would hide the mattress as soon as the lens is more than about 67 mm behind it. At 86 mm this happens only from about 143 mm.

The review also named gaps, which this design closes:
- **Heat:** inlets in the floor and outlets under the head overhang.
- **Night picture:** camera without infrared filter and two infrared LEDs, included in the runtime.
- **Stray light:** a black hood encloses the camera, and its rim lies on the head shell.
- **Microphone:** behind the mouth, away from Pi and air slots.
- **Privacy:** captive slider in front of the camera.
- **Space:** screw columns stand in front of and behind the battery, straps use their own posts.

## System design

From bottom to top: feet, base body with battery, straps, air space, Raspberry Pi under the deck, light board, glowing head. The camera module sits at the front of the head below the mouth. Switch and charging port sit at the back.

**Coordinate system.** The origin lies on the shelf below the centre of the head. Z points upwards, the face looks towards -y. The arms stand at 22.5° plus multiples of 45°, so one gap points exactly forwards and one exactly backwards.

{{main_dimensions}}

{{subassemblies}}

**Assembly sequence**
1. Set the inserts in base body, head and bezel.
2. Mount feet, switch, charging port, indicator, power board, battery, thermal cut-outs and straps in the base body.
3. Fit eyes and mouth with the microphone from inside into the head.
4. Preassemble the hood with camera and ribbon, then clamp it against the bezel with slider and pane.
5. Fit heat spreader, Pi with memory card and light board to the deck, plug in the ribbon, screw the deck to the head.
6. Join the plug connector, put the head on, tighten four screws from below.

## Sizing

All material values are unverified assumptions.

### Runtime
Consumption: P = 1.5 + 0.7 + 0.3 + 0.3 + 0.05 = 2.85 W

t = C · U · η / P = 10 Ah · 3.7 V · 0.85 / 2.85 W = **11.0 h** (target 10 h)

The reserve is only 10 %. With 80 % of its capacity left, the pack lasts 8.8 h.

**Current peak:** 1.4 A (Pi) + (0.7 + 0.3 + 0.3 + 0.05) W / 5 V = **1.67 A** (limit 2.5 A).

### Heat in operation, FEM case `heat`
The battery loses 2.85 W / 0.85 - 2.85 W = 0.50 W. In total 3.35 W become heat, including the light.

| Zone | Sources | Total |
|---|---|---|
| Below the deck | 59 % of the Pi 1.12 W, microphone and sensor 0.05 W, battery 0.50 W | 1.67 W |
| In the head | 41 % of the Pi through heat spreader and deck 0.78 W, light 0.3 W, camera 0.3 W, infrared 0.3 W | 1.68 W |

Conductances (U through a wall about 3.4 W/m²K, from inside 6, outside 9 W/m²K and 3 mm PETG with 0.2 W/mK):

| Path | Calculation | W/K |
|---|---|---|
| Body wall | 3.4 · 0.022 m² | 0.075 |
| Floor | estimated through the 3 mm air gap | 0.016 |
| Ventilation | flow 0.6 · √(2 · 9.81 · 0.04 · 12/300) ≈ 0.11 m/s through gap under the floor (1240 mm²), inlets (1590 mm²) and outlets (1190 mm²) in series, together 757 mm² | 0.09 |
| Deck beside the heat spreader | 2.9 · 0.0063 m² | 0.018 |
| Head | 3.45 · 0.0506 m² | 0.175 |

Balance with the excess temperatures T1 (below) and T2 (head):
- 1.67 = (0.075 + 0.016 + 0.09) · T1 + 0.018 · (T1 - T2)
- 1.68 + 0.018 · (T1 - T2) = 0.175 · T2

This gives T1 = 9.3 K and T2 = 9.6 K. The air reaches about 34 °C below and 35 °C in the head.

- **Battery:** 34.3 + 0.50 / (6 · 0.017) = **39 °C** (limit 45 °C)
- **Battery with half the ventilation:** T1 = 12.0 K, so **42 °C**
- **Battery without vents:** T1 = 17 K, so about 47 °C. The slots are therefore necessary.
- **Outer surface:** on average 25 + 3.4 · 9.3 / 9 = 28.5 °C, with twice the heat flow near the Pi about **32 °C** (limit 40 °C)
- **Room temperature reserve:** the battery stays 14 K above the room. The shutdown at 50 °C is only reached in a room of about 36 °C.

**Raspberry Pi.** On its own, the board would become too hot: 1.9 W over 0.0039 m² with 10 W/m²K gives +49 K. An aluminium plate of 84 x 72 x 1.5 mm between Pi and deck spreads the heat.
- Conductance: free plate 7 · 0.0041 + board 10 · 0.00195 + through the deck 5.5 · 0.00605 = 0.082 W/K
- Board: 34.5 + 1.9 / 0.082 + 1.5 (thermal pad) = 59 °C, plus 10 K to the processor: **69 °C** (limit 75 °C)

**FEM setup:** sources as in the table, film coefficient 9 W/m²K outside at 25 °C. Inner air as a solid with 0.12 W/mK (assumed). Ventilation as a heat sink in the lower air space, one run with 0.09 W/K and one with 0.045 W/K. Heat spreader and Pi are separate bodies. Targets: `fem_heat_t_battery_max_c` ≤ 45, `fem_heat_t_surface_max_c` ≤ 40.

### Heat while charging
Loss 15 % of 7.5 W = 1.1 W in the pack, everything else off. T1 = 1.1 / 0.197 = 5.6 K, plus 1.1 / (6 · 0.017) = 10.8 K in the pack: **41 °C**. With 10 W it would be about 47 °C, so the power board limits the current to 1.5 A.

Charging during operation would exceed 45 °C. The changeover switch makes this impossible.

### Blanket over everything
With 0.3 m²K/W of additional resistance and closed vents, the battery would reach about 62 °C in operation. Protection has two stages:
- **Software:** alarm at 47 °C, shutdown at 50 °C. With 0.4 W of residual power the battery then cools down to about **29 °C**.
- **Hardware:** two thermal cut-outs on the pack open at 55 °C, one in the output line and one in the charging line. They work without software.

### Camera temperature
0.45 W in the module: camera 0.3 W and infrared LEDs 0.15 W, with the series resistor on the light board. The bezel leads away 0.009 W/K and the hood 0.017 W/K. With 31 °C of mixed ambient temperature: 31 + 0.45 / 0.026 = **49 °C** (limit 50 °C, assumed). The reserve is small, so the hood needs its vents.

### Tipping stability
Feet at a radius of 87 mm, eight of them: smallest edge distance 87 · cos 22.5° = 80.4 mm. Mass about 0.9 kg, centre of gravity at about 46 mm.

- Tipping angle: atan(80.4 / 46) = **60°** (target 30°)
- Tipping force at the top: 0.9 · 9.81 · 80.4 / 165 = **4.3 N** (target 2 N)

### Strength of an arm, FEM case `arm`
50 N at the outermost point, 100 mm from the centre. Base body fixed at the screw columns, so that wall and floor deform too.

| Section | Lever | Vertical σ = 6 F l / (b h²) | Sideways σ = 6 F l / (h b²) |
|---|---|---|---|
| Root at the body, 18 x 26 mm | 34 mm | 0.84 MPa | 1.21 MPa |
| Thinnest point, 18 x 16 mm | 24 mm | 1.56 MPa | 1.39 MPa |

Safety against 45 MPa: about **29**. The target is 4, because the layer bond may carry only half and notches are not included.

The arms are this thick because of their shape and drop resistance. A drop from 0.8 m (about 7 J) onto one arm would mean around 2350 N with 3 mm of stopping distance, about 73 MPa. That is above yielding, so an arm may break. The battery straps would also be overloaded at this deceleration. Trial A-55 has to show whether the housing stays closed. Targets: `fem_arm_safety` ≥ 4, `fem_arm_deformation_mm` ≤ 1.

### Camera field of view
Mattress 1200 x 600 mm, near edge 1000 mm away and 600 mm lower, camera tilted by 15°.

- Near corner in the camera system: depth 1000 · cos 15° + 600 · sin 15° = 1121 mm
- Horizontal: atan(600 / 1121) = 28.2°, half the field of view is 51°, **22.8° of reserve**
- Vertical near: atan(600 / 1000) - 15° = 16.0°, half the field of view is 33.5°, **17.5° of reserve**
- Vertical far: 15° - atan(600 / 1600) = -5.6°, well inside

**Shelf edge:** the lens may be at most 86 / (600 / 1000) = 143 mm behind it. The front arms project about 27 mm beyond the lens, leaving **116 mm** (target 50 mm).

**Own arms:** the lower edge of the view falls at 48.5°. Above the arm tips it is still about 53 mm high, the tips are only 25 mm high.

**Opening:** the bezel front lies 7.5 mm in front of the lens. Required half width 7.5 · tan 51° + 1.5 = 10.8 mm, available 11.5 mm. Required half height 7.5 · tan 33.5° + 1.5 = 6.5 mm, available 10 mm.

### Infrared light
Two LEDs with about 30 mW of radiant power each in a cone of ±35° (1.14 sr) give 0.053 W/sr. The mattress corners lie at most 28° to the side, so inside the cone.

- Centre of the near edge: 0.053 / 1.17² · 0.51 = 20 mW/m²
- Far corner: 0.053 / 1.81² · 0.33 = **5.3 mW/m²** (target 5 mW/m²)

 Whether the picture is good enough is decided by trial A-27.

### Screws
| Connection | Load | Capacity | Safety |
|---|---|---|---|
| Head, 4 x M3 | 100 N pull | 4 · 250 N | 10 |
| Battery straps, 4 x M3 | 0.19 kg · 10 g = 18.6 N | 4 · 250 N | 54 |
| Strap bending | 9.3 N in the middle, span 76 mm, section 20 x 4 mm: 3.3 MPa | 45 MPa | 13 |
| Deck, 4 x M3 | 0.08 kg · 10 g = 8 N | 4 · 250 N | over 100 |
| Bezel, 4 x M2.5 | 50 N pull | 4 · 150 N | 12 |
| Foot, 1 screw | 50 N pull | 200 N | 4 |

### Print size
The largest part is the base body with about 192 x 192 x 53 mm. On a bed of 220 x 220 mm about 14 mm remain on each side.

## Electronics

Everything runs on 5 V from a finished battery pack. The app calculates 3.3 V consumers back to the 5 V side.

{{devices}}

{{signals}}

**Power budget:** 2.86 W on average from the device list, 37 Wh · 0.85 / 2.86 W = **11.0 h**. Peak current 1.64 A of the 2.5 A the pack delivers, 34 % of reserve.

**Protection, from the inside to the outside:**
1. The software warns at 47 °C and shuts down at 50 °C.
2. Two thermal cut-outs open at 55 °C, one in the output line and one in the charging line. They work without software.
3. A resettable fuse directly behind the plug of the pack protects the leads. It holds 2.5 A at 23 °C and about 1.9 A at 50 °C.
4. The pack has its own protection circuit.

**Changeover switch:** either the pack feeds the device, or the port feeds the pack through the power board with at most 1.5 A. Both never happen at once, A-56 follows the current in both positions.

**Between base and head** there are two plug connectors, two poles for the supply and three for the sensor. The ground of the sensor only runs over its own connector, otherwise the whole current could return through the thin sensor lead.

**Light:** six warm white LEDs with 200 Ω each, 60 mA together, switched to ground by a MOSFET with hardware PWM. The two infrared LEDs lie in series with 36 Ω at about 61 mA. A resistor at each gate keeps both dark while the computer starts.

## Software

{{settings}}

- **Order:** the protection of the battery runs in the main loop and waits neither for network nor camera. If the loop hangs, systemd restarts the program within 30 s.
- **Sensor failure:** an unreadable value never counts as cool. Alarm at once, shutdown after 10 minutes.
- **Battery level:** the pack offers no measurement. The program counts the hours since the last full charge and warns after 9 h.
- **Picture and infrared** only run while somebody watches, for at most two viewers.
- **Page:** encrypted, with a password, only in the home network, nothing is stored. The alarm sounds on the phone, but only while the page is open and the screen is on.

## Detailed design

### B1 Base body with arms
- **Base body:** round bowl, 132 mm outside, 3 mm of wall and floor. It prints on its flat underside at z = 3 mm.
- **Arms:** each arm narrows smoothly behind the body and ends in an upright disc, 26 mm in diameter and 16 mm thick, 12 mm beside the arm axis. The outer face carries a spiral groove, 1.8 mm deep, so the curls face the viewer. Front and rear arms curl away from the camera and from the charging port. The disc is cut flat by 0.15 of its diameter at the bottom.
- **Root:** the arm is about 30 mm high where it meets the body.
- **Feet:** rubber foot, 10 mm in diameter, in a 2 mm deep recess under every disc, held by a screw. It projects 3 mm and creates the air gap below the floor.
- **Screw columns:** four columns with 11 mm diameter and a 7 mm bore from below. The web at the top is 6 mm thick. The M3 x 16 screw passes through web and deck into the insert in the head. A nylon washer keeps it captive. It lies in a pocket, 7.5 mm in diameter and 1 mm deep, so that the web and deck still touch.
- **Air:** twelve floor slots of 3 x 45 mm between the ribs, 35 wall slots of 3 x 18 mm with rounded ends at a height of 36 to 54 mm. Five slots each sit in seven arm gaps, 6 mm apart from centre to centre, the rear gap stays free for the switch.
- **Marking:** engraved on the underside, 0.6 mm deep.

### B2 Power supply
- **Battery pack:** lies flat on 3 mm high ribs so that air flows below it. It is offset by 3 mm towards -x, which leaves about 18 mm for the angled plug at the +x end. Low side ribs hold its position.
- **Straps:** two flat straps at x = ±30 mm across the pack, with 1 mm of soft foam underneath, screwed to posts on the floor. Their ends are fully rounded (radius 10 mm), so that they clear the screw columns with the largest pack.
- **Switch and port:** one above the other in the rear wall, on flat pads. The port sits at 18 mm, the switch at 40 mm. Each needs at most 22 mm of depth inside.
- **Changeover switch:** two poles. One position connects the pack output to the device, the other connects the charging port to the pack input.
- **Power board:** stands between the two front screw columns, limits charging to 1.5 A and controls the charge indicator.
- **Charge indicator:** 3 mm LED next to the port. It lights up while charging and goes out when the battery is full.
- **Thermal cut-outs:** two pieces on top of the pack between the straps.
- **Cables:** angled plugs at pack and Pi. The slack of 150 mm lies in front of the pack.
- **Temperature sensor:** flat on top of the pack between the -x strap and the thermal cut-outs, held by heat-conducting tape. A DS18B20 needs 5 x 5 x 4 mm and does not fit under the strap.

### B3 Head shell with face
- **Head shell:** ellipsoid shell of translucent PETG, 148 mm wide, with 2.4 mm of wall. It prints on its rim, and only the inner crown needs support.
- **Bosses:** eight bosses inside at the rim, 8 mm high, with M3 inserts from below.
- **Camera opening:** 60 mm wide, upper corners with a radius of 8 mm, so the bridge when printing is only 44 mm.
- **Eyes:** two black discs, 22 mm in diameter, at about z = 128 mm (42 mm above the camera axis) and x = ±36 mm. Two shallow recesses each, filled with white paint, are the sparkle. A flange of 27 mm holds them from inside, a dot of glue prevents them from falling inwards.
- **Cheeks:** two coral discs, 14 mm in diameter, held like the eyes.
- **Mouth:** smiling arc, 32 mm wide, 32 mm above the camera axis, also with a flange inside. This leaves room for the camera hood below and the eye flanges beside it. Five holes with 1.5 mm diameter lead to the microphone, which is screwed to the back with two M2 screws and sealed with a foam ring.

### B4 Electronics deck with light
- **Deck:** white disc, 3 mm thick, with screw bosses on its top: 5 mm high for the light board, 3 mm for the Pi. It prints on its flat underside. The lower zone and the light chamber are separated by it.
- **Raspberry Pi:** hangs lengthwise below the deck, camera connector facing forwards, micro-USB sockets to the side with angled plugs. Four thread-forming M2.5 x 12 screws from below pass through Pi, spacer sleeve and heat spreader into the deck. The memory card is accessible at the rear end.
- **Heat spreader:** laser-cut aluminium plate, 84 x 80 x 1.5 mm with rounded corners at least 10 mm away from the wall, flat against the underside of the deck. A thermal pad connects it to the back of the Pi.
- **Light board and inner diffuser:** LED ring in the middle of the deck. The cup-shaped diffuser with 2 mm of wall covers it, and three M2.5 x 8 screws hold both together. The board also carries the dimmer and the series resistor of the infrared LEDs.
- **Ribbon slot:** 40 mm in front of the centre, sealed with foam against light. A second slot beside it leads the wires of microphone, infrared LEDs and light board.

### B5 Camera module
- **Bezel:** 68 x 36 mm, rounded, with an opening of 43 x 20 mm. Its back follows the curve of the head. It prints on its front face.
- **Offset:** the camera sits 10 mm left of the centre (towards -x). This gives the slider space to park within the same opening.
- **Slider:** coral leaf, 23 x 24 x 1.5 mm, travels 20 mm between bezel and pane. It overlaps the opening by 2 mm at top and bottom and cannot come out. The grip ridge projects through the opening.
- **Pane:** clear PMMA, 46 x 25 x 2 mm, clamped by the hood.
- **Hood:** black box with a rim, holds the camera with four M2 screws. Angled slots let warm air out into the head without letting light in.
- **Infrared LEDs:** one on each side of the opening in the bezel, separated from the lens by the hood.
- **Fastening:** four M2.5 screws from inside pull hood and bezel together and clamp the head shell. The screws lie inside the 60 mm wide opening.

## Parameters

{{parameter}}

## Assumptions and open points

The full list of assumptions and notes is in spec.json. These points matter most:

- **Purchased parts are not measured.** Hole patterns and sizes of Pi, camera, microphone, light board, switch and port must be checked before printing.
- **Runtime has little reserve.** The power of the camera stream comes from a single, unverified source. A full overnight run should confirm it.
- **Heat is calculated with estimated coefficients.** With half the ventilation the battery has only 3 K of reserve, the camera only 1 K. Trial A-58 measures the temperatures before the first night.
- **Covered device.** Alarm and thermal cut-outs limit the temperature, but the monitor then stops. The device must never stand where a blanket can fall over it.
- **Alarm if the stream stops.** The app must report this, otherwise silence is mistaken for a sleeping baby.
- **3D printing is external in the machine park.** The entries there are sample values. The build volume comes from the knowledge base.
- **No approval test.** The design is for personal use and does not replace supervision of the baby.


## Changed while finishing the model

The agents of the app worked out concept, coarse model, base body, power supply and head. Claude finished the rest in the project thread. Where this section differs from the sizing above, it applies.

| Subject | Before | Now | Reason |
|---|---|---|---|
| Arms | 18 mm wide, disc in the arm plane | Smooth arms, curls facing outwards | Looks more like an octopus |
| Face | Eyes 20 mm, coral bezel | Eyes 22 mm with sparkle, cheeks, white bezel | The bezel looked like a second mouth |
| Joint height `split_z` | 56 mm | 58 mm | Battery further away from the Raspberry Pi |
| Wall slots | 12 mm long | 18 mm long | More cooling air |
| Heat spreader | 84 x 72 mm | 84 x 80 mm, corners rounded | Rectangular corners made a hot spot on the wall |
| Inner diffuser | Flat cup | Upper part as 45 degree cone | Only a small roof to bridge when printing |

**FEM results**
- Arm at 50 N: safety and deformation see requirements A-19 and A-20. The safety is far below the hand calculation (29), because the thin wall and the screw columns give way, not the arm itself.
- Heat with half the ventilation: battery and housing see A-06 and A-07. The vent flow and all film coefficients are estimates.
- Camera: the balance now uses the measured areas of bezel and hood with 8 W/m²K on both sides and gives a value close to the limit of 50 °C.

**Reviews.** No independent review agent has seen the finished model.

**Temperature sensor.** K34 is modelled as a DS18B20 in a TO-92 housing (5 x 5 x 4 mm). It lies flat on the pack between the left strap and the thermal cut-out, glued with thermal tape.

**Known limitation.** The print meshes were checked for gaps in the standard size only. At some parameter limits the mesh of the camera hood K27 has gaps although the solid is valid.
