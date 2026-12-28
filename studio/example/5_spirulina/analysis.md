# Spirulina system for the garden

## Task

**Problem.** Spirulina is an edible cyanobacterium. It grows in shallow, warm, strongly alkaline water and is harvested by filtering through a fine cloth. At home there is no system that combines tank, circulation, protection and harvest.

**Goal.** A system that can be set up in the garden should, by calculation, deliver 10 g of dried spirulina per day in the warm months and be assembled from ordered parts with DIY tools.

**Scope.** The design includes frame, culture tank, driven circulation, protective hood and harvest station. It does not include drying, pressing of the harvest, nutrient solution, starter culture, power supply, wiring, heating and winter operation.

**Important before eating any of it:** Only use a tested starter culture (Arthrospira platensis) and have the harvest tested for microcystins in a laboratory.

## Requirements

F = fixed requirement, M = minimum requirement, W = wish. “guidelines-spirulina.md” is the knowledge base. Its section “Framework” is itself an assumption and not a specification of the user.

| No. | Requirement | Target | Type | Source |
|---|---|---|---|---|
| A01 | Assembly with frame, tank, driven circulation, hinged hood and harvest station | all five present | F | User |
| A02 | Really buildable | made parts producible in the machine park, no violations of sheet metal rules | F | User |
| A03 | Water surface for 10 g/day | ≥ 2.5 m² | M | guidelines-spirulina.md |
| A04 | Culture depth at least | 100 mm | F | guidelines-spirulina.md |
| A05 | Culture depth at most | 200 mm | F | guidelines-spirulina.md |
| A06 | Freeboard above the culture | ≥ 40 mm | M | Assumption |
| A07 | Length of the closed system | ≤ 2600 mm | M | guidelines-spirulina.md |
| A08 | Width of the closed system | ≤ 1400 mm | M | guidelines-spirulina.md |
| A09 | Frame, tank full to the brim: safety against yielding | ≥ 2 | F | User (FEM), limit assumed |
| A10 | Frame, tank full to the brim: deformation | ≤ 4 mm | F | User (FEM), limit assumed |
| A11 | Paddle wheel turns with the hood closed | ≥ 360 degrees | F | User (MuJoCo) |
| A12 | Paddle wheel runs without collision | ≤ 1 mm³ | F | User (MuJoCo) |
| A13 | Hood opens wide | 75 degrees, verified ≥ 74 | F | User (MuJoCo), angle assumed |
| A14 | Hood moves without collision | ≤ 1 mm³ | F | User (MuJoCo) |
| A15 | Bearing force of the hood hinges | ≤ 600 N | M | Assumption |
| A16 | Hand force on the hood | ≤ 60 N | W | Assumption |
| A17 | Parts in contact with the medium food-safe and resistant to alkali, no aluminium, no zinc | met | F | guidelines-spirulina.md |
| A18 | 12 V at the system, power supply outside the splash zone, RCD 30 mA | met | F | guidelines-spirulina.md |
| A19 | Protection against leaves, insects, rain and children falling in | lockable hood | F | guidelines-spirulina.md |
| A20 | Wheel drive stops when the hood is opened | hood switch | F | Assumption |
| A21 | Operation while standing, tank rim at least | 850 mm | M | guidelines-spirulina.md, dimension assumed |
| A22 | Operation while standing, tank rim at most | 950 mm | M | guidelines-spirulina.md, dimension assumed |
| A23 | Set-up by two people: heaviest single part | ≤ 60 kg | M | guidelines-spirulina.md, limit assumed |
| A24 | Empty mass of the system | ≤ 160 kg | W | Assumption |
| A25 | Two-stage filtering | pre-screen 200 µm, filter 30 to 50 µm | F | guidelines-spirulina.md |
| A26 | Control the temperature of the culture | target 35 to 37 °C, never above 38 °C | F | guidelines-spirulina.md |
| A27 | Air inlet in the left gable, gross without deducting the grille | ≥ 45 000 mm² | M | Assumption |
| A28 | Ground clearance of the paddles | ≥ 15 mm | M | Assumption |
| A29 | Roof pitch of the hood | ≥ 7 degrees | M | panel supplier, link under sizing |
| A30 | Tank can be emptied through a drain valve, a remainder for wiping out is allowed | valve present | M | Assumption |
| A31 | Parts do not interfere | ≤ 1 mm³ | F | project rule |
| A32 | Rotating parts outside the hood firmly covered, motor and control box rainproof | cover, IP65 | F | Assumption |
| A33 | Frame with load on the harvest station: safety | ≥ 2 | F | User (FEM), limit assumed |
| A34 | Frame with load on the harvest station: deformation | ≤ 5 mm | F | User (FEM), limit assumed |

## Blackbox

**Overall function:** produce biomass.

| Quantity | Input | Output |
|---|---|---|
| Energy | Sunlight, 12 V power, hand force | Heat loss, flow, evaporation |
| Material | Water, nutrient salts, starter culture, CO2 from the air | wet spirulina, filtrate (returns to the tank), oxygen, water vapour |
| Signal | Speed, hood open or closed, pump on | Temperature with alarm, level, colour of the culture |
| Disturbances | Wind, rain, leaves, insects, overheating, cold nights, foreign germs | Dripping water, cleaning water |

## Function structure

| No. | Sub-function | Solution |
|---|---|---|
| T1 | Carry load | Aluminium frame on six adjustable feet |
| T2 | Hold culture | bent stainless steel tank with baffle |
| T3 | Circulate culture | paddle wheel with 12 V gear motor |
| T4 | Protect, warm and ventilate culture | transparent hinged hood with gas springs, air inlet and fan with thermostat |
| T5 | Pump culture | submersible pump, runs only for harvesting |
| T6 | Separate biomass | pre-screen and filter cloth in the harvest tray |
| T7 | Return filtrate | return line through the tank wall |

Culture and filtrate run in a circuit. Light and heat come in through T4, motion through T3.

```mermaid
flowchart LR
  S["Sunlight"] --> T4["Protect, warm, ventilate"]
  E["Power 12 V"] --> T3["Circulate"]
  E --> T4
  E --> T5
  T4 --> T2["Hold culture"]
  T3 --> T2
  T2 --> T5["Pump"]
  T5 --> T6["Separate biomass"]
  T6 --> P["Wet spirulina"]
  T6 --> T7["Return filtrate"]
  T7 --> T2
  T1["Carry load"] --> T2
```

## Solution variants

All variants have to fit on 2600 x 1400 mm, get a hood and filter in two stages.

### V1 Liner pond with pump
A wooden frame with a plywood floor carries a food-safe liner. Two submersible pumps circulate. Harvesting is done over a loose sieve on the rim.
- Advantages: light, probably the cheapest raw material, can be built with hand tools.
- Disadvantages: folds collect deposits, the liner is vulnerable, wood suffers from permanent moisture. The pumps shear the thread-like culture on every pass.

### V2 Stainless steel raceway tank with paddle wheel
A bent tank of 1.4404 stands on an aluminium frame. A baffle forms a ring channel, driven by a slow paddle wheel. A pump only delivers into a fixed filter tray for harvesting, the filtrate runs back by itself.
- Advantages: smooth and easy to clean, gentle circulation, durable, fixed harvest station.
- Disadvantages: a lot of stainless steel, bending and welding, moving parts in the tank.

### V3 Cascade of three shallow trays
Three stainless steel trays stand like stairs. The culture runs down, a continuous pump lifts it back. The filter sits in a switchable bypass.
- Advantages: handy single parts, good gas exchange at every step.
- Disadvantages: continuous pump operation, more sealing points, less usable surface. During a power failure water collects in the lowest tray.

## Evaluation

Scores from 0 (insufficient) to 4 (very good). The independent reviewer awarded them, I took them over unchanged.

| Criterion (weight) | V1 | V2 | V3 |
|---|---|---|---|
| Hygiene and durability (25) | 1: Folds collect deposits, the liner is vulnerable. | 3: Smooth and durable, but seams and bearings need cleaning. | 2: Good material, but three tanks and many lines. |
| Yield and gentle circulation (25) | 2: Surface achievable, pumps probably shear more. | 3: Surface achievable and gentle, but without yield reserve. | 1: Continuous pump with lift stresses the culture. |
| Buildability and assembly (20) | 3: Simple and light if wood and liner are purchased. | 2: Producible, but close to the sheet size limit. | 2: Handy parts, but three welded tanks. |
| Cost (15) | 4: Probably the cheapest raw material. | 1: A lot of 1.4404, welding and drive. | 1: Even more sheet than V2 and a continuous pump. |
| Operation and harvest (15) | 1: Loose sieve. | 3: Fixed station with free return. | 2: Filter has to be monitored. |
| **Utility value (0 to 4)** | **2.10** | **2.50** | **1.60** |

**Decision: V2.** Hygiene and gentle circulation matter most for a food product. The lead over V1 is moderate. If cost matters most, V1 is the fallback solution. No prices were available, the cost scores are estimates.

## Sizing

All results here are rough calculations. The FEM and MuJoCo cases are defined, they are only calculated in stage 3.

Metrics:
- EN AW-6060 T66: Rp0.2 ≥ 160 MPa, E = 69 000 MPa, 2700 kg/m³ ([thyssenkrupp data sheet](https://datenblaetter.thyssenkrupp.ch/en_aw_6060_0717.pdf))
- 1.4404: Rp0.2 ≥ 200 MPa, E = 200 000 MPa, 8000 kg/m³ ([Team Edelstahl](https://www.teamedelstahl.de/en/materials/1-4404/))
- PC multiwall sheet 10 mm: 1.7 kg/m², U = 3.0 W/m²K, 80 % light transmission, minimum pitch 7 degrees ([Deutsche Kunststoffbedachungen](https://deutsche-kunststoffbedachungen.de/collections/10mm))
- Culture: density 1020 kg/m³ (assumption)

### 1 Yield
Water surface A = 2.44 m x 1.03 m = **2.51 m²**, yield = A x areal yield.

| Case | Areal yield | Yield |
|---|---|---|
| without added CO2, upper value [J] | 4 g/m² day | **10.0 g/day** |
| measured outdoors with carbonate [F] | 7 to 8 g/m² day | 17.6 to 20.1 g/day |

[J] and [F] are in guidelines-spirulina.md with left. So without carbonate the target can only be reached under good conditions. Cool or cloudy days deliver less.

### 2 Water mass
- In operation, 150 mm deep: V = 2.44 x 1.03 x 0.15 = 0.377 m³ = **377 litres**, m = 0.377 x 1020 = **385 kg**
- Full to the brim, 200 mm deep: V = 503 litres, m = **513 kg**, weight force 5030 N

### 3 Harvest volume
The filtrate runs back into the tank and dilutes the culture. For 10 g at 0.5 g/l:
V = 377 x ln(0.5 / (0.5 − 10/377)) = **about 21 litres** per day. With reserve it is sized for 50 litres. At 5 l/min the pump runs for 4 to 10 minutes. The open filter area is 0.50 x 0.17 = 0.085 m². Whether the cloth lets 5 l/min through has to be shown by a test.

### 4 Drive
The target is a flow of 0.2 m/s. Common in such raceway ponds is 0.15 to 0.30 m/s ([Chiaramonti et al.](https://www.sciencedirect.com/science/article/abs/pii/S0306261912005624)). Roughness n = 0.012 and loss coefficient K = 2 per bend come from [Musgrove](https://eprints.soton.ac.uk/420751/1/Ed_Musgrove_phd_thesis_WEEG_03.05.18.pdf).

- Channel 0.514 x 0.15 m: cross-section 0.0771 m², hydraulic radius R = 0.0771 / 0.814 = 0.095 m
- Friction over 4.4 m: h1 = v² n² L / R^(4/3) = 0.04 x 0.000144 x 4.4 / 0.0432 = 0.6 mm
- Two bends: h2 = 2 K v² / 2g = 2 x 2 x 0.04 / 19.62 = 8.2 mm
- Volume flow Q = 0.2 x 0.0771 = 0.0154 m³/s
- Hydraulic power P = ρ g Q h = 1020 x 9.81 x 0.0154 x 0.0088 = **1.4 W**
- Wheel efficiency 0.2 (cautious assumption, up to 0.5 in tests according to [Li et al.](https://link.springer.com/article/10.1007/s00449-013-1103-3)): shaft power **6.8 W**
- Torque, calculated unfavourably at 20 rpm: M = 6.8 / 2.09 = **3.2 Nm**
- Chosen: gear motor 12 V, 8 Nm, IP65, adjustable from 10 to 30 rpm. Reserve factor 2.5. Calculated power consumption about 14 W, 0.33 kWh per day.

The guideline gives 20 to 30 rpm for a diameter of 0.7 m. Only a wheel of 0.4 m fits here. At 20 rpm so much flows back through the gaps at the wheel that only about 0.16 m/s can be expected. The operating point is therefore **25 rpm**: the paddle tip then runs at 0.52 m/s, the paddle centre at 0.35 m/s. The exact value is set in a test with water.

Shaft Ø 20: wheel weight 75 N over a 540 mm span gives 13 MPa and 0.16 mm deflection. Torsion at 8 Nm: 5 MPa. Uncritical.

**MuJoCo case `wheel`:** The paddle wheel turns at least one revolution at 25 rpm with the hood closed, counter-torque 3.2 Nm. Target: `mbs_wheel_paddle_wheel_max_deg` ≥ 360, `mbs_wheel_collision_mm3` ≤ 1.

### 5 Frame, hand calculation
Tube 50 x 50 x 3: I = (50⁴ − 44⁴)/12 = 208 500 mm⁴, W = 8340 mm³.

| Load with tank full to the brim | N |
|---|---|
| Water | 5030 |
| Tank with baffle | 520 |
| Hood | 275 |
| Wheel and drive | 110 |
| Harvest station with a person leaning on it | 600 |
| **Total, rounded** | **6600** |

- Side rails, two spans of 1220 mm each: q = 6600 / 2 / 2490 = 1.33 N/mm. M = q L²/8 = 247 000 Nmm, σ = **30 MPa**, safety 160/30 = **5.4**.
- Deflection as a single-span beam (unfavourable): 5 q L⁴ / (384 E I) = 2.7 mm
- Inner cross members, 1100 N over 1040 mm: σ = 17 MPa, deflection 1.1 mm
- Unfavourable total 3.8 mm, so below 4 mm
- Middle leg: 1.25 q L = 2020 N, compression 3.6 MPa. Buckling load with free head: π² E I / (2 x 560)² = 113 kN. No buckling.
- Sideways knock 630 N across, on the four corner legs only: 158 N x 560 mm / 8340 mm³ = 11 MPa
- Foot Ø 60 mm: 0.71 N/mm² on the ground

**FEM case `rack`:** The tube frame with gusset plates stands on the six foot faces, firmly supported there. 6600 N act vertically downwards, evenly on the top faces of the seven cross members. Target: `fem_rack_safety` ≥ 2, `fem_rack_deformation_mm` ≤ 4. FEM is needed because the hand calculation does not represent the corner connections.

**FEM case `harvest`:** Same supports. 6000 N act evenly on the seven cross members, 600 N vertically on the top faces of the two harvest brackets. The front side rail carries about 3670 N in this case, 11 % more than in the first case, and is twisted with about 89 Nm. Target: `fem_harvest_safety` ≥ 2, `fem_harvest_deformation_mm` ≤ 5.

### 6 Tank sheet 1.5 mm
Pressure at the bottom when full to the brim: 1020 x 9.81 x 0.2 = 0.0020 N/mm². Clear width between the cross members 357 mm.
- Continuous: σ = (q L²/12) / 0.375 = **57 MPa**, deflection 1.5 mm
- End span, unfavourably hinged: σ = 85 MPa, safety 2.3. Deflection at most 7.5 mm, the bottom bulges slightly there.
- Side wall as a cantilever: 36 MPa, the rim flange stiffens it further

### 7 Hood and gas springs
Mass about 28 kg, weight 275 N. The centre of gravity is 571 mm in front of and 190 mm above the pivot axis. Two stainless steel gas springs with 300 mm stroke, extension force 150 N, about 42 % force increase on compression ([Krausse](https://krausse-gmbh.de/Gasfedern/Gasdruckfedern-V4a-AISI-316/)).

Mounting points relative to the pivot axis: on the frame 200 mm to the front and 237 mm down, on the closed hood 415 mm to the front and 111 mm up. Distance closed 409 mm, open 696 mm, stroke needed 287 mm. The spring must be 700 mm long when extended including joints.

| Opening | Moment hood | Moment both springs | Hand force at the front |
|---|---|---|---|
| 0 degrees | 157 Nm closing | 124 Nm opening | lift 30 N |
| 35 degrees | 99 Nm closing | 81 Nm opening | lift 16 N |
| 50 degrees | 61 Nm closing | 64 Nm opening | about 0 |
| 75 degrees | 10 Nm opening | 37 Nm opening | 43 N to close |

When open, the front edge is almost 2 m high and cannot be reached from the front. So a pull strap hangs from the handle. There the hand acts with a lever arm of 0.98 m, closing takes 48 N.

**MuJoCo case `hood`:** The hood rotates about the rear axis from 0 to 75 degrees, its own weight and both gas springs act, stop at 75 degrees. Target: `mbs_hood_hood_max_deg` ≥ 74, `mbs_hood_hood_bearing_force_n` ≤ 600, `mbs_hood_collision_mm3` ≤ 1.

### 8 Wind and tipping
- Hood open: the springs hold up to a wind of about 6.5 m/s from behind (26 Pa x 1.2 x 2.74 m² x 0.55 m = 47 Nm). Do not open above that.
- Hood closed, 25 m/s, tank empty: the side wind tips with 770 Nm, the suction on the roof with 857 N x 0.52 m = 446 Nm, together **1216 Nm**. The dead weight only resists with 140 x 9.81 x 0.52 = 714 Nm. **When empty, the system must be anchored.**
- Anchor force: (1216 − 714) / 1.04 = 483 N per long side, spread over two lugs. With a safety factor of two, each of the four anchor lugs must hold about 500 N.
- Hood closed, 25 m/s, tank filled: stabilising moment about 2700 Nm, safe.
- Lift-off of the hood: suction 857 N − weight 275 N + upward spring force 359 N = **941 N**. Three hinges and two latches take it and must each carry at least 500 N.

### 9 Temperature
- Full sun, 800 W/m²: about 800 x 2.51 x 0.8 x 0.8 = 1290 W into the culture. Without losses it rises by **2.9 K per hour**. So overheating is the greatest danger.
- Fan requirement: outdoor air at 28 °C and 50 % humidity contains 58 kJ/kg, saturated air at 36 °C 136 kJ/kg. If the air becomes 70 % saturated (assumption), it takes up 55 kJ/kg. Needed are 1290 / 55 000 = 0.0235 kg/s, i.e. **about 76 m³/h**.
- Chosen: 12 V fan 120 x 120 mm with at least 150 m³/h at the top of the right gable. The supply air enters low through the left gable. A thermostat switches the fan on at 34 °C, an alarm reports 37 °C. A shading net lowers the load further.
- In full sun the cooling evaporates up to about 1.8 litres per hour. This water has to be topped up.
- Night, 15 K colder: loss about 580 W, the culture cools by **1.3 K per hour**.
- **Status of A26: plausible by calculation, not verified.** Only a trial run with water on a hot day shows whether it is sufficient.

### 10 Harvest bracket
600 N on two brackets, 148 mm in front of the mounting face: 44 Nm per bracket. Sheet 3 mm, 60 mm high: σ = 44 000 / 1800 = 25 MPa. The M6 screws get about 1.5 kN of tension and therefore go through the whole tube.

## Shape

**Coordinate system.** Origin on the ground below the tank centre. x runs lengthwise, y across to the back towards the hinges, z upwards. The operating side is at negative y.

**Structure from bottom to top (nominal dimensions in mm)**

| Level | z | Content |
|---|---|---|
| Feet | 0 to 40 | 6 adjustable feet Ø 60 at x = 0 and ±1220, y = ±520 |
| Legs | 40 to 600 | 6 tubes, length 560 |
| Side rails | 600 to 650 | 2 tubes, length 2490, outer faces at y = ±545 |
| Cross members | 650 to 700 | 7 tubes, length 1090, pitch 406.7 |
| Support | 700 to 703 | 7 EPDM strips, separate aluminium and stainless steel |
| Tank | 703 to 904.5 | inside 2440 x 1030 x 200, sheet 1.5, rim flange 25 outwards |
| Culture | 704.5 to 854.5 | do not model as a body |
| Hood | 907.5 to about 1320 | 270 high at the front, 7 degrees pitch, 3 mm seal on the flange |

**Frame.** The beams lie on top of each other. The load goes down through compression, the screws only hold the position. On the outside there are 3 mm thick gusset plates: six lengthwise, one per leg, and four crosswise on the end faces of the corner legs (x = ±1245). At x = 0 there is no crosswise plate. Four anchor lugs sit on the inside of the corner legs, their base legs lie on the ground next to the adjustable feet.

**Tank.** Blank about 2888 x 1478 mm, fits on the 3000 x 1500 mm sheet. Walls up, rim bent outwards, four corners welded watertight. The baffle (1410 long, 195 high, foot 30) stands in the middle and is welded all round. At both ends 515 mm remain for the turn. The drain valve sits at x = 1015, y = 400 between two cross members.

**Circulation.** The wheel stands in the front channel at x = −450, axis 220 mm above the tank bottom (z = 924.5). It has two spiders, six paddles 460 x 130 mm and 20 mm ground clearance. The shaft lies in two plastic blocks: one on the front rim, one on the baffle. Outside follow coupling and motor on a Z-bracket. A fixed sheet covers coupling and shaft between hood and motor plate. The hood has a recess open at the bottom at the front for shaft and bearing, 70 mm wide and up to 33 mm above the shaft axis, nominally 50 mm high.

**Hood.** Two gable sheets, one middle rib with 40 mm flange and four longitudinal angles carry six multiwall sheets. The sheets meet on the rib so that their webs run along the slope. Angles outside at y = ±530, sheets in front of them. The pivot axis is at y = 556, z = 912. Three U-brackets carry the hinges. The gas springs sit outside on the gables. The left gable has the 400 x 120 mm air inlet with grille and removable cover at the bottom. The right gable has an opening of 110 x 110 mm with grille at the top, the fan sits inside. When open, the hood protrudes about 400 mm to the back, keep 500 mm clear there. A handle in the middle at the front, a lockable latch at each of x = ±1000.

**Harvest station.** Tray 600 x 265 x 110 mm at the front right, x = 250 to 850, y = −825 to −560, bottom at z = 950. In it, on two strips, lies the filter frame (40 µm) and on top of it the pre-screen frame (200 µm). The cloths lie in loosely and are lifted out with the harvest. Delivery line and return (1/2 inch, fitting at most Ø 34) go through the tank wall at z = 879. So the hood stays closed while harvesting. If a cloth clogs, the water runs over the frame edge (z = 1047) into the 20 mm wide gap to the tray and from there into the return. The tray rim is 13 mm higher. A timer limits the pump to 10 minutes.

**Assembly sequence**
1. Bolt the frame together, align the feet, glue on the support strips, fasten the anchor lugs to the ground.
2. Put the tank on with two people.
3. Slide the bearing blocks onto the shaft, insert the wheel, couple the motor, screw on the cover.
4. Fit hinge brackets, hood and finally the gas springs.
5. Fit harvest station and lines, then check for leaks with water for 24 hours.
6. Trial run with water: set the speed, watch the temperature on a hot day.

**Parameters**

| Name | Value | min | max | Meaning |
|---|---|---|---|---|
| tank_length | 2440 | 2430 | 2440 | inner length, limited at the bottom by the water surface, at the top by the floor space |
| culture_depth | 150 | 120 | 150 | water level |
| prop_length | 560 | 530 | 600 | determines the rim height |
| profile_wall | 3 | 3 | 5 | wall thickness of the tubes |
| wheel_diameter | 400 | 400 | 410 | axis height = 20 + half the diameter |
| paddle_count | 6 | 4 | 6 | integer |
| hood_height_front | 270 | 270 | 300 | height at the front edge |
| hood_slope | 7 | 7 | 10 | degrees |
| hood_opening | 75 | 70 | 75 | degrees |
| harvest_length | 600 | 500 | 600 | tray length |
| harvest_depth | 265 | 240 | 265 | tray depth |

The inner width of 1030 mm and the tank depth of 200 mm are fixed. Dependent dimensions: frame length = tank_length + 50, baffle length = tank_length − 1030, recess height of the hood = axis height above tank bottom − 170. Below a hood opening of 75 degrees A13 is missed, but the part remains buildable.

## Assumptions and open points

**Assumptions**
- Two people, 5 g per person and day, floor space and operation only in warm months come from the assumed framework of the knowledge base.
- The machine park contains sample values (example: true). Producibility is only certain with real data.
- Density of the culture, wheel efficiency, load allowances, air conditions and limits for deformation, hand force and mass are engineering assumptions.
- Dimensions of the purchased parts (motor, pump, fan, gas spring, hinge, feet, valve, box) are placeholders and must be matched when ordering.

**Open points and warnings**
- **Polycarbonate does not permanently tolerate aqueous alkalis** ([Ledrays](https://www.ledrays.com/wp-content/uploads/2019/03/Polycarbonate-Resistance-to-Various-Chemicals-and-Products-0219DA.pdf)). It does not touch the culture but may get splashed. Rinse the sheets regularly and treat them as wear parts.
- Filter cloths made of polyamide instead of polyester, because polyester degrades in alkali ([PFM Screen](https://www.polyestermeshbelts.com/special-belts/alkali-resistant-mesh-belts.html)). Have the supplier confirm food approval.
- The tank needs box tooling for 200 mm deep walls. In width the blank leaves only about 11 mm of margin per side.
- Weld seams must be pickled and passivated, which only an external company can do.
- Long tubes do not fit on the machining centre. Holes are made by hand during assembly, the gusset plates serve as a template.
- Not modelled but necessary are screws, cables, hood switch, thermostat with alarm, timer, shading net, safety strap and pull strap.
- For emptying, set the feet so that the tank tilts slightly towards the valve. The bulging bottom holds back a remainder, which is wiped out.
- In wind above 6.5 m/s the hood stays closed. When empty, the system is anchored.
- Heating is not provided. On cool nights the yield drops.
