# Baby sock comfort temperature pod

## Task

A removable sensor on a child's foot shall measure temperature through a sock and give an adult a persistent-cool-foot notice on an iPhone. The concept is a small, readily buildable assembly with no more than three subassemblies and approximately ten component types. It follows the safety framework in `guidelines-baby-sock-sensor.md`: a protected sealed pod, no charging on the child, no accessible small parts, and explicit treatment of missing or invalid data.

This is a full concept analysis because the product combines electronics, software, a battery, heat dissipation and safety-relevant retention. It is an adult-supervised comfort indicator and home prototype, not a medical device, baby monitor or SIDS-prevention product. A cool foot alone does not establish that a baby is too cold; the message therefore asks the adult to check the chest or back of the neck.

## Use

1. **Set up the room station and phone.** The existing Raspberry Pi remains in its purchased case, uses its certified supply and stands at least 1 m from the cot. The adult connects it to the home network, opens its local page in iPhone Safari and checks that pod advertisements arrive. Optional ntfy push remains off until the adult enters a validated topic in the external `NTFY_TOPIC` station-service configuration; no child's name is entered. The station is not part of the wearable or its bill of materials.
2. **Commission a dry pod.** With the pod off the sock, the adult inspects K01/K02 for cracks, K03 for a continuous gasket and captive USB plug, and all four K09 screws for full seating. A tool is required to open the lid. The adult checks that the phone page identifies the pod state and that its data age updates. The sealed metal skin-side window, 42 x 36 mm footprint and rounded edges are the relevant handling surfaces.
3. **Charge before dressing.** The adult removes the pod completely from K10, opens the captive USB plug and connects a certified USB supply. The closed +x end of the pocket blocks connector insertion while the pod is seated, so charging on the baby is geometrically excluded. The pod reports **charging/not measuring** and does not issue comfort readings. Charging uses the board's 50 mA default, never its 100 mA option. The adult disconnects and dries the pod before refitting the USB plug.
4. **Dress and start.** The adult slides the pod into the outside-ankle pocket with its flat window toward one thin fabric layer, then tucks the 8 mm flap fully into its integral sewn retaining channel and starts a confirmed fitting session on the phone. There are no straps, cords, magnets or skin adhesives. The pocket has 2 mm total unstretched ease in length and width and must not compress the ankle. The software remains in warm-up for 15 min after renewed contact.
5. **Operate daily.** Two TMP117 modules sample at the inner and outer metal windows, the firmware applies only its validated ambient compensation, and the pod sends BLE advertisements. The station, not Safari Web Bluetooth, receives them. The phone shows temperature, trend, state and data age. Only valid on-foot readings below 28 °C for a continuous 15 min trigger the cool-foot message; readings above 36.5 °C for 15 min trigger a warm-foot check. Both ask for an adult assessment rather than diagnose.
6. **Remove and clean.** The adult opens the flap, removes the complete pod and only then washes the sock/pocket according to its textile instructions. The pod is not machine washed. It is wiped with a damp cloth while its lid and USB plug are closed, then dried. The gasket, USB seat, screws and housing are inspected for moisture, damage or contamination before reuse.
7. **Maintain.** Before each use the adult checks pocket seams, flap retention, smooth edges and freedom from swelling. Any crack, battery swelling, corrosion, moisture, loose screw, impaired seal, damaged seam or unexpected heating means immediate removal from service. The battery is not user-replaceable; tool opening is a workshop operation with electrical precautions. Actual pack and module masses are recorded during procurement.
8. **Deal with faults.** Sensor failure produces **sensor fault**; uncertain contact produces **off-foot** or **warming up**; USB power produces **charging/not measuring**. After 3 min without a valid advertisement the phone says **no connection**, never **all fine**. A network/push failure cannot refresh the reading or create reassurance. Hardware pack protection, the series PPTC and series thermal cut-off act independently of software.
9. **Dismantle and discard.** Keep the pod off the child and disconnect USB. Remove four K09 screws with the correct tool, lift K02, preserve K03 for inspection and disconnect K06. The electronic modules, finished protected power module, printed shell, metal windows and textile are separated for the locally appropriate waste routes. No loose cell is exposed or reused.

## Requirements

| No. | Requirement | Type | Level | Test | Passed if | Source |
|---|---|---|---|---|---|---|
| A-01 | Measure foot temperature through one sock-fabric layer and transmit a timestamped reading by Bluetooth Low Energy advertising | F | System | Software test | Simulate valid inner and outer TMP117 samples on the pod. A BLE advertisement must contain both raw values, the compensated 31.2 °C foot estimate, sample/advertisement sequences and timestamps, valid-sensor status and the current contact state. | User; guidelines-baby-sock-sensor.md |
| A-02 | Show the reading and a persistent-cool-foot notice on an iPhone without relying on Web Bluetooth in Safari | F | System | Software test | Feed simulated BLE advertisements to the room station and open its page as an iPhone Safari client. The current value, trend and applicable notice must appear without a direct browser-to-pod Bluetooth connection. | User; guidelines-baby-sock-sensor.md |
| A-03 | Retain the pod in a sewn pocket on the outside of the ankle with an overlapping flap and one fabric layer at the temperature window | F | Subassembly B3 | Visual check | Front, rear and section views must show the pod fully inside the outside-ankle pocket, the 8 mm flap tucked into its integral sewn retaining channel, the closed pocket end over USB, and only one fabric layer between window and skin side. | guidelines-baby-sock-sensor.md |
| A-04 | Closed pod length is 42 mm | W | Subassembly B1 | Measurement on the model | pod_length_mm == 42 | guidelines-baby-sock-sensor.md |
| A-05 | Closed pod width is 36 mm | W | Subassembly B1 | Measurement on the model | pod_width_mm == 36 | guidelines-baby-sock-sensor.md |
| A-06 | Closed pod height is 12 mm | W | Subassembly B1 | Measurement on the model | pod_height_mm == 12 | guidelines-baby-sock-sensor.md |
| A-07 | Modelled wearable mass including the simplified pocket is at most 15 g | M | System | Measurement on the model | mass_kg <= 0.015 | guidelines-baby-sock-sensor.md; pocket inclusion is an assumption |
| A-08 | Use no more than ten different component types | M | System | Measurement on the model | part_type_count <= 10 | User |
| A-09 | Use no more than three subassemblies | M | System | Measurement on the model | subassembly_count <= 3 | User |
| A-10 | No unintended solid interference in the seated assembly | M | System | Measurement on the model | collision_mm3 <= 1 | Methodology |
| A-11 | The closed pod must not fit into the 31.7 mm diameter small-parts cylinder | M | Subassembly B1 | Measurement on the model | small_parts_cylinder_fit == 0 | guidelines-baby-sock-sensor.md; cylinder value unverified there |
| A-12 | Battery, screws, lid and sensor window are not accessible or detachable without a tool; the USB seal is captive | M | Subassembly B1 | Physical test | First inspect closed/exploded CAD views for four tool-driven screws, captured power module and windows, trapped gasket and tethered USB plug. Then verify tool torque, screw/boss pull-out, drop/impact and tether tear; afterwards no released component may remain on the wearable or pass the applicable small-parts gauge. | guidelines-baby-sock-sensor.md |
| A-13 | Lid screws carry an assumed 20 N handling separation load with stress below 80 MPa | M | Part K09 | Calculation | calc_lid_screw_stress_mpa <= 80 | Assumption |
| A-14 | Printed housing walls are at least 1.2 mm thick; the separate sealed metal thermal windows are dimensioned independently | M | Subassembly B1 | Measurement on the model | minimum_housing_wall_mm >= 1.2 | guidelines-baby-sock-sensor.md |
| A-15 | Printed lid-to-base locating clearance is at least 0.2 mm per side | M | Subassembly B1 | Measurement on the model | lid_locating_clearance_mm >= 0.2 | guidelines-baby-sock-sensor.md |
| A-16 | Accessible outside edges have a radius of at least 2 mm | M | Subassembly B1 | Measurement on the model | minimum_outer_radius_mm >= 2 | guidelines-baby-sock-sensor.md |
| A-17 | In normal operation the hottest skin-side surface remains at or below 38 °C with 36 °C skin and 25 °C room | M | System | FEM | fem_skin_t_inner_max_c <= 38 | guidelines-baby-sock-sensor.md |
| A-18 | The 100 mAh protected pack provides at least 48 h calculated runtime in normal operation | M | Subassembly B2 | Circuit check | elc_runtime_h >= 48 | guidelines-baby-sock-sensor.md; 48 h target and duty-cycle currents are assumptions |
| A-19 | The 3.3 V rail retains at least 20 % current reserve at simultaneous peak load | M | Subassembly B2 | Circuit check | elc_rail_sys_3v3_reserve_pct >= 20 | Assumption |
| A-20 | Current reaches the electronics through both independent battery-line protections; USB reaches the battery only in charge state and through the charger | M | Subassembly B2 | Circuit check | operate: E03 reaches E01, cut by E04, E05; operate: E01 reaches E06; operate: E02 does not reach E03; charge: E02 reaches E03, cut by E01, E04, E05; charge: E02 reaches E06, cut by E01 | guidelines-baby-sock-sensor.md |
| A-21 | A USB cable cannot be inserted while the pod is seated in the pocket; charging requires removal from the sock | M | System | Measurement on the model | usb_connector_insertion_travel_worn_mm <= 0 | guidelines-baby-sock-sensor.md |
| A-22 | In charge state the pod does not measure or issue comfort readings and explicitly reports charging/not measuring | M | System | Software test | Apply simulated USB power. The acquisition function must not request TMP117 samples, normal comfort advertisements must stop, and the available status must read charging/not measuring. | guidelines-baby-sock-sensor.md |
| A-23 | Default 50 mA charging does not exceed 0.5 C for the 100 mAh pack | M | Subassembly B2 | Calculation | calc_charge_c_rate <= 0.5 | guidelines-baby-sock-sensor.md |
| A-24 | In powered fault trials the independent pack/PPTC/thermal protection interrupts current within 10 s, the accessible surface stays at or below 48 °C, and no smoke or fire occurs | M | Subassembly B2 | Physical test | Off the child and behind appropriate laboratory protection, apply powered output short, stalled-charger and local-heating faults with software disabled. Record current, accessible surface temperature and interruption time; all three limits must pass and the pack must not swell, smoke or ignite. | Hardware architecture from guidelines-baby-sock-sensor.md; 48 °C/10 s prototype screening target is an unverified assumption |
| A-25 | After a valid on-foot reading below 28 °C for 15 min, ask the adult to feel the chest or back of the neck; never state as fact that the baby is too cold | M | System | Software test | After adult-confirmed fitting and warm-up, simulate 27.5 °C and a settled 18 °C cold-on-foot case for 14 min and then 15 min. No notice may fire early or classify low temperature alone as off-foot; at 15 min the cool-foot notice, trend and neck/chest instruction must appear without a diagnostic claim. Repeat at the cool-threshold setting corners. | guidelines-baby-sock-sensor.md; threshold and delay are adjustable assumptions |
| A-26 | After a valid on-foot reading above 36.5 °C for 15 min, issue an overheating-check note | M | System | Software test | After warm-up, simulate 36.7 °C on-foot readings for 15 min. The warm-foot note must appear only after the delay and must advise an adult check rather than diagnose. | guidelines-baby-sock-sensor.md; threshold and delay are adjustable assumptions |
| A-27 | Warm-up, off-foot and lost/invalid contact states have their own messages and never produce a cold-baby or all-clear message | M | System | Software test | Simulate low readings during warm-up, an adult-ended fitting session, an abrupt removal step and unstable contact. Each state must be labelled and timers inhibited; separately verify that a stable, adult-confirmed cold foot remains eligible for A-25 rather than becoming off-foot merely because its absolute temperature is low. | guidelines-baby-sock-sensor.md |
| A-28 | No reading for 3 min produces no connection, never all fine | M | System | Software test | Stop simulated advertisements at a normal reading. At 179 s retain the last-reading age warning; at 181 s show no connection and suppress normal, cool-foot and all-clear claims. | guidelines-baby-sock-sensor.md |
| A-29 | Sensor communication or plausibility failure produces sensor fault and inhibits comfort decisions | M | System | Software test | Simulate I2C timeout, invalid data and out-of-range samples. The pod must advertise sensor fault and the station must suppress cool, warm and all-clear decisions while showing the fault. | guidelines-baby-sock-sensor.md |
| A-30 | Phone page shows trend and the comfort-only limitations: adult nearby, not a medical device or baby monitor, no SIDS prevention, check chest or neck | M | System | Software test | Render the phone page from simulated normal, cool and stale data. Every state must retain the limitation text and age of data; normal and cool states must show the temperature trend. | guidelines-baby-sock-sensor.md |
| A-31 | Optional ntfy push is off by default, uses only the entered topic without a child's name, and network loss cannot create a false all-clear | M | System | Software test | Verify no push with the default empty external NTFY_TOPIC, inspect a configured message for absence of personal names, and reject an identifying topic. Simulate network/push loss while the station runs and then station loss in an already loaded page; the browser watchdog must show no connection and never all fine. | guidelines-baby-sock-sensor.md |
| A-32 | Closed pod resists saliva, sweat and wipe cleaning without moisture reaching the battery or electronics | M | Subassembly B1 | Physical test | With USB plug and lid installed, apply simulated sweat/saliva splashes and a damp-cloth wipe, dry the exterior and inspect inside for moisture. Perform only off the child; reject any ingress, swelling or corrosion. | guidelines-baby-sock-sensor.md |
| A-33 | The perimeter gasket and captive USB plug have 0.15 to 0.25 mm designed compression at their sealing faces | M | Subassembly B1 | Measurement on the model | minimum_seal_compression_mm >= 0.15 | Assumption implementing the seal requirement in guidelines-baby-sock-sensor.md |
| A-34 | The sock is washable only after the complete pod has been removed | M | Subassembly B3 | Visual check | An exploded use view must show the empty pocket/flap as the only textile-attached structure, with every electronic and enclosure component removed together as one pod. | guidelines-baby-sock-sensor.md |
| A-35 | No cord, cable loop, magnet or skin adhesive is present on the baby | M | System | Visual check | All-around views of the worn configuration must show only the smooth pod inside its textile pocket, with no external wire, loop, magnet or adhesive interface. | guidelines-baby-sock-sensor.md |
| A-36 | The pocket provides at least 2 mm total geometric ease in length and width around the pod | M | Subassembly B3 | Measurement on the model | pocket_minimum_ease_mm >= 2 | Assumption based on guidelines-baby-sock-sensor.md non-constriction rule |
| A-37 | Pocket, seams and rigid pod do not constrict the ankle or create a pressure point | M | Subassembly B3 | Physical test | On an instrumented infant-ankle form spanning the intended sock sizes, perform 100 donning/movement/snag cycles. Reject constriction, focal pressure, flap release or pod migration above 3 mm; also attempt USB insertion at worst fit. No child trial is implied. | guidelines-baby-sock-sensor.md |
| A-38 | After inner/outer ambient compensation, assembled foot-temperature indication is within ±0.3 °C of a reference between 25 and 37 °C over the intended room, fabric and contact range | M | Part K05 | Physical test | Compare the complete pod against a traceable surface reference at 25, 32 and 37 °C after settling, at room temperatures 16, 20 and 25 °C, with 0.5 and 1.2 mm fabric and the minimum/maximum accepted pocket contact. Validate the compensation at every combination; maximum absolute error must be 0.3 °C, otherwise the absolute thresholds remain disabled. | Assumption; TMP117 typical device accuracy is from guidelines-baby-sock-sensor.md |
| A-39 | Each printed housing part fits within the assumed 220 x 220 x 250 mm printer envelope | M | Subassembly B1 | Measurement on the model | printed_parts_within_printer == 1 | guidelines-baby-sock-sensor.md; printer unverified |
| A-40 | No accessible product rail exceeds 5 V DC | M | Subassembly B2 | Circuit check | elc_voltage_max_v <= 5 | Methodology; USB and battery architecture from guidelines-baby-sock-sensor.md |
| A-41 | Bounding parameter configurations remain within mass and interference limits | M | System | Configuration | Compact modules and minimum housing stock (wall = 1.2, fit_clearance = 0.2, lid_thickness = 1.5, seal_thickness = 1, seal_compression = 0.15, battery_length = 20, sensor_board_size = 8, fabric_thickness = 0.5, window_thickness = 0.5, edge_radius = 2): mass_kg <= 0.015 and collision_mm3 <= 1; Largest modules and maximum housing stock (wall = 1.4, fit_clearance = 0.3, lid_thickness = 2, seal_thickness = 1.2, seal_compression = 0.25, battery_length = 25, sensor_board_size = 10, fabric_thickness = 1.2, window_thickness = 0.8, edge_radius = 4): mass_kg <= 0.015 and collision_mm3 <= 1 | Methodology |
| A-42 | Worn USB charging exclusion survives textile fit, tolerance and manipulation | M | System | Physical test | Using the actual USB plug and pocket at worst dimensional and stretch corners, attempt connector insertion through the closed end, flap and pod migration positions. No cable connection may be possible until the complete pod is removed. | guidelines-baby-sock-sensor.md |
| A-43 | At least two closed-pod outer dimensions exceed 32 mm | M | Subassembly B1 | Measurement on the model | pod_dims_above_32_count >= 2 | guidelines-baby-sock-sensor.md |

## Black box

**Overall function: sense foot temperature and advise the supervising adult.**

| Flow | Inputs | Outputs |
|---|---|---|
| Energy | Protected 3.7 V battery energy; 5 V USB energy only while removed for charging; 36 °C skin boundary and 25 °C room in the thermal design case | Approximately 2 mW normal electrical/heat load; BLE radiation; controlled charging heat off the body |
| Material | Pod and one-layer sock contact; ambient air; incidental sweat/saliva; damp-cloth cleaning | Temperature-window contact; no intended material emission; textile is washed only after pod removal |
| Signal | Inner/outer TMP117 I2C samples; adult fitting confirmation; USB-power state; BLE reception at station; numeric settings and external ntfy topic configuration | BLE raw/compensated values and heartbeats; phone value/trend/state; cool or warm check; warm-up, off-foot, charge, sensor-fault and no-connection messages |
| Disturbances | Poor contact, fabric variation, ambient change, radio/network loss, stale packets, I2C faults, print/seal defects, screw/seam damage, battery or charger fault | Decisions inhibited for invalid states; visible fault/stale state; pack protection, PPTC and thermal cut-off limit electrical/thermal faults independently of firmware |

## Function structure

SF1 encloses and protects the electronics. SF2 converts inner-window and outer-window temperatures into a compensated foot estimate; absolute decisions remain disabled until the calibration matrix passes. SF3 supplies energy and provides software-independent interruption. SF4 validates, classifies and advertises the reading. SF5 maintains freshness, evaluates persistence and notifies the phone. SF6 retains the pod and blocks USB while worn. SF7 makes removal, washing, inspection and off-body charging possible.

```mermaid
flowchart LR
    A["Skin through one fabric layer"] --> B["SF2 Sense temperature"]
    C["SF3 Protected battery energy"] --> B
    C --> D["SF4 Validate and advertise"]
    B --> D
    E["SF1 Enclose and protect"] --> B
    F["SF6 Retain pocket and cover USB"] --> E
    D --> G["SF5 Receive, check freshness and decide"]
    G --> H["Phone trend and comfort-check message"]
    I["SF7 Remove pod"] --> J["Wash textile or charge off body"]
```

The signal chain is deliberately separated into pod and station software. Loss of the station or network does not turn into a normal state. The protection chain is hardware, not a software branch.

## Solution variants

### V1 — Removable sealed pod in a sewn outside-ankle pocket

A rounded PA12 pod contains all electronics. Four screws retain a gasketed lid, sealed anodised aluminium windows provide thermal paths, and a sewn pocket with an integral tuck-channel flap retains the pod. The pocket's closed end covers USB. The textile is washed after pod removal.

**Advantages:** clear thermal path; no intended tool-free small-part release; washable textile; geometric charging exclusion; straightforward prototype assembly; replaceable electronics; ten component types. **Disadvantages:** a local rigid area remains; real pocket pressure and retention need validation; additive and textile processes are both required; notification depends on the separate station.

### V2 — Permanently encapsulated sensor pod in a removable sensor liner

All electronics are permanently encapsulated in a sensor liner worn beneath a washable outer sock. The entire liner is removed for charging and is not machine washed.

**Advantages:** very few closure parts; no removable pod in the textile; potentially smooth exterior. **Disadvantages:** permanent USB sealing conflicts with charging access; moisture and heat are trapped; inspection and battery replacement are difficult; damage can require replacement of the whole textile-electronics assembly; prototype manufacture is least accessible.

### V3 — Reusable pod clamped over the sock with a tool-released textile dock

A mechanical dock clamps the sensing window over an ordinary sock and covers USB until a tool releases it.

**Advantages:** transferable between socks; ordinary sock can be washed after removal; direct window contact. **Disadvantages:** clamp force can constrict or create pressure points; additional retainers increase small-part and snag risks; fabric thickness changes retention and thermal contact; tool release complicates daily use.

## Evaluation

| Criterion | Weight | V1 — Removable sealed pod in a sewn outside-ankle pocket | V2 — Permanently encapsulated sensor pod in a removable sensor liner | V3 — Reusable pod clamped over the sock with a tool-released textile dock |
|---|---|---|---|---|
| Child safety and containment | 35 | 3 | 2 | 1 |
| Measurement quality and low skin temperature | 20 | 3 | 2 | 2 |
| Buildability and part count | 20 | 3 | 1 | 2 |
| Daily use, cleaning and maintenance | 15 | 3 | 1 | 2 |
| Comfort and textile compatibility | 10 | 2 | 2 | 1 |
| Utility value in % |  | 72.5 | 41.2 | 38.8 |

The weighted results are V1 **72.5/100**, V2 **41.25/100** and V3 **38.75/100**. Safety and containment carry the greatest weight. V1 is preferred because it combines a closed oversized pod, washable textile, a defined one-fabric-layer thermal path and physical charging exclusion without introducing a clamp. The independent concept review found that V1 remains first under the examined weight variations.

This is a concept choice, not approval for use on a child. V1's unresolved physical burdens are pocket pressure, seam/screw retention, real moisture sealing, skin response and actual sensor/radio performance. The required virtual tests address size, mass, interference, small-parts geometry, normal skin-side temperature, runtime, circuit paths and software messages; they do not remove those physical tests.

## System design

The product has three subassemblies. **B1, the sealed pod enclosure**, carries everything else. **B2, the sensing and protected power module**, sits in its cradle and against its window. **B3, the textile pocket interface**, surrounds B1 and closes over its USB end. The room station and phone are external system elements, not additional product subassemblies.

The coordinate origin is the centre of the skin-side window face. **Z points upward away from the skin**, with z=0 at that face and z=12 mm at the default outer lid. X follows the 42 mm pod length and Y its 36 mm width. The operating/front side is -y. USB points along +x into the pocket's closed end; the insertion flap is at the opposite end. The inner sensor window is offset toward -x so the controller, power module and inner sensor can occupy separate plan regions. A second metal window at x=0 in the lid carries the outer compensation sensor; it measures the pod's outside thermal environment and does not contact skin.

The base and lid share the external pod envelope. The controller sits with its USB receptacle near the +x wall; the finished protected power module occupies the opposite y region. Two identical flex sensors are pressure-held through electrically insulating thermal pads to separate sealed aluminium windows. Their integral tails avoid additional wire components. The pack and modules are retained by printed cradles with the stated per-side clearance. The lid is screwed, not snapped. A single custom-moulded captive silicone component provides the compressed perimeter seal and tethered USB plug. The simplified textile model includes only the pocket and tuck flap, not an unverified complete infant sock.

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

| No. | Subassembly | Task | Interfaces | Parts |
|---|---|---|---|---|
| B1 | Sealed pod enclosure | Carry and protect all electronics, present a smooth skin-side sensing window, and prevent tool-free access. | B2 presses its sensor pads against B1's sealed metal windows and sits in the base cradle at the USB end face; B3 surrounds the closed 42 x 36 x 12 mm envelope and covers USB. Shared pod, wall, clearance, window, seat, bay and port dimensions govern the fits. | K01, K02, K03, K07, K09 |
| B2 | Sensing and protected power module | Measure temperature, validate and advertise data, and provide protected battery operation and off-body USB charging. | Controller, two flex sensors, pads and the finished protected power module mount in B1 on the controller-seat, battery-bay, window-centre and USB-axis dimensions. Each TMP117 package is pressure-held through K08 to a K07 window; integral flex tails avoid separate wire BOM items and no conductor crosses into B3. | K04, K05, K06, K08 |
| B3 | Textile pocket interface | Retain the pod on the outside ankle without a cord or clamp, maintain one fabric layer at the window and block USB while worn. | The unstretched pocket follows B1's pod length, width and port location with the specified ease. Its integral 8 mm tuck flap locks into a sewn channel without loose closures. The closed +x end covers USB; the opposite flap opens only for complete pod removal before washing or charging. | K10 |

## Sizing

### Envelope, internal fit and small parts

The default closed envelope is 42 x 36 x 12 mm. Two plan dimensions exceed the guideline's 32 mm screen:

- `42 mm > 32 mm` and `36 mm > 32 mm`.
- The virtual small-parts test additionally tries the complete closed pod in all orientations against a Ø31.7 mm cylinder. The cylinder value is explicitly unverified in `guidelines-baby-sock-sensor.md`, so a correct physical gauge remains necessary.

At the default wall, the clear cavity plan is:

`L_i = 42 - 2 x 1.2 = 39.6 mm`

`W_i = 36 - 2 x 1.2 = 33.6 mm`

The side-by-side controller/battery width budget is:

`17.8 + 12 + 2 x 0.2 + 1.0 separator = 31.2 mm < 33.6 mm`

The longest default pack leaves `39.6 - 25 = 14.6 mm` total x allowance. The clear internal height is:

`H_i = 12 - 1.2 base - 1.5 lid - 0.8 seal = 8.5 mm`

Thus the nominal 5 mm-high controller fits without covering the sensor window. At the most restrictive parameter corner, installed seal thickness is `1.2 - 0.25 = 0.95 mm`, so `H_i = 12 - 1.4 - 2.0 - 0.95 = 7.65 mm`. This still accommodates the 5 mm controller and the local 1.6 mm outer sensor above it. The power module is capped at 25 mm and each sensor at 10 mm to preserve the layout at the worst wall/clearance corner. Scenario checks cover the bounding mass/interference configurations. Actual connector overhang, flex tails and module dimensions must be measured before release.

### Mass

A preliminary density/volume roll-up gives approximately 6.0 g for the window-cut PA12 shells, 0.5 g seal, 1.0 g controller, 0.6 g for two flex sensors, 2.2 g protected power module, 0.21 g for two aluminium windows, 0.03 g pads, 0.2 g screws and 2.0 g simplified textile:

`m_total = 6.0 + 0.5 + 1.0 + 0.6 + 2.2 + 0.21 + 0.03 + 0.2 + 2.0 = 12.74 g`

This is below 15 g, but purchased masses and the porous textile density are estimates. CAD mass is therefore a required measurement and measured procurement values must replace the estimates.

### Lid connection

No child load is available. For a screening calculation only, assume a 20 N handling load trying to separate the lid, equally shared by four M1.4 screws. With an unverified tensile stress area of 1.15 mm² per screw:

`F_screw = 20 / 4 = 5 N`

`sigma = F/A = 5 / 1.15 = 4.35 N/mm² = 4.35 MPa`

The check limit is 80 MPa. This verifies only screw tensile stress under the assumed load. PA12 thread pull-out, screw torque, creep, impact and pocket-seam retention cannot be established from this calculation and require physical tests. The thermal pads transmit only the sensors' light contact load, not structural pod retention. Textile strength calculation is omitted because no sourced fabric, seam or infant load data are available.

### Normal-operation skin temperature

The normal electrical load is about `(0.55 + 0.05 + 0.05) mA x 3.3 V = 2.145 mW`; the FEM uses a conservative **3 mW** total: 2.2 mW controller, 0.2 mW at each sensor and 0.4 mW in the power module. It applies 36 °C skin and 25 °C ambient with `h = 5 W/(m² K)` outside, and runs both 0.5 and 1.2 mm cotton corners. Anodised aluminium conductivity is assumed `167 W/(m K)`, pad conductivity `3 W/(m K)`, contact conductance `1000 W/(m² K)` and cotton `0.05 W/(m K)`.

For a one-dimensional sanity check using a 100 mm² metal-window area:

`R_window = 0.0006 / (167 x 0.0001) = 0.036 K/W`

For the 6 x 6 mm thermal pad:

`R_pad = 0.0003 / (3 x 0.000036) = 2.78 K/W`

For a 1500 mm² fabric contact area:

`R_fabric = 0.0008 / (0.05 x 0.0015) = 10.7 K/W`

If all 3 mW flows toward the skin:

`DeltaT = 0.003 x (0.036 + 2.78 + 10.7) = 0.041 K`

`T_skin-side approximately = 36 + 0.041 = 36.04 °C < 38 °C`

The metal window removes the large insulating-window resistance of the initial concept. The outer window/sensor supports ambient compensation, but compensation coefficients are not assumed valid: the physical matrix spans 16, 20 and 25 °C room, both fabric thicknesses and both contact limits. Absolute thresholds remain disabled unless ±0.3 °C assembled accuracy passes.

The hand estimate is only a sanity check. The governing test is steady thermal FEM `skin`, with the defined heat split, window/pad contacts and both fabric corners. Mesh doubling must change the hottest result by less than 0.05 °C. This is normal operation only; it does not qualify a short, charger fault or battery failure.

### Battery runtime and rail reserve

The assumed duty cycle samples both sensors every 10 s, advertises every 2 s at nominal 0 dBm and sleeps between activities. Its assumed average on the 3.3 V rail is:

`I_avg = 0.55 controller/BLE + 2 x 0.05 TMP117 = 0.65 mA`

The energy-based estimate with 0.85 end-to-end conversion/system efficiency is:

`t = (0.1 Ah x 3.7 V x 0.85) / (0.00065 A x 3.3 V) = 146.7 h`

An explicit additional factor-of-two margin for cutoff, ageing and unmodelled duty-cycle losses gives **73.3 h**, above 48 h. The circuit check uses the rail network, while the hand calculation makes the energy units and margin reproducible. Simultaneous peak current is `20 + 2 + 2 = 24 mA`; against the assumed 50 mA rail:

`reserve = (50 - 24) / 50 x 100 = 52 % > 20 %`

These are not maker standby claims. Regulator topology/capability, CircuitPython sleep, BLE transmit current and pack cutoff/capacity remain unverified and must be measured on the finished device. Changing sampling, advertising or transmit power requires recalculation.

### Charging and protection

`C-rate = 50 mA / 100 mAh = 0.5 C`

The 100 mA board option would be 1.0 C and is forbidden. In operate state, pack current passes through the PPTC and thermal cut-off to the controller/regulator. In charge state, USB reaches the pack through the onboard charger and both series protections; USB is absent in operate state. The protected pack itself supplies a third independent protection element. A 100 mA-hold PPTC could theoretically permit `3.7 V x 0.1 A = 0.37 W`, over 120 times the normal FEM heat, and a pack-coupled cut-off need not protect every local hot spot. Device presence is therefore not accepted as fault proof. With software disabled, powered short, stalled-charger and local-heating trials must interrupt within 10 s, keep the accessible surface at or below the assumed 48 °C screening target and produce no swelling, smoke or fire. These targets remain unverified engineering assumptions, not a standards-compliance claim.

## Detailed design

### B1 — Sealed pod enclosure

- **K01 housing base:** one PA12 SLS/MJF printed tray, 42 x 36 mm outside, with a sealed seat for the inner metal window, rounded exterior, controller/power-module cradles and screw bosses. Printed walls remain at least 1.2 mm. Printing is external because the machine park has no internal additive station.
- **K02 lid:** one PA12 printed cover with a sealed outer-window seat, locating lip at 0.2 mm per-side default clearance and four tool-driven screw positions. Its outside is smooth and rounded; no snap tab is accessible in the pocket.
- **K03 captive gasket/USB plug:** one custom external-moulded silicone component trapped at the lid joint, with a tethered plug seating in the USB surround. Free thickness is 1.0 mm by default and designed closed compression is 0.2 mm; both seals stay within 0.15–0.25 mm at parameter limits. The virtual compression check supplements, but does not replace, ingress testing.
- **K07 thermal windows:** two identical 8 x 8 x 0.6 mm anodised EN AW-6061 plates, laser cut and externally coated, captured and sealed in K01/K02. One faces the sock and one the outside pod environment. The anodising provides electrical isolation; window conductivity and seal durability need material data.
- **K09 screws:** four M1.4 x 6 stainless screws clamp the lid and gasket. They require a tool and are inaccessible in the seated pocket. Actual boss depth and thread-forming suitability require procurement data and pull/torque trials.

### B2 — Sensing and protected power module

- **K04 controller:** 21 x 17.8 x approximately 5 mm XIAO nRF52840 board. It supplies 3.3 V, runs CircuitPython, advertises over BLE and charges at its default 50 mA. Its USB receptacle faces +x through the covered housing opening.
- **K05 sensors:** two identical TMP117 flex modules on shared D4/SDA and D5/SCL. The inner address is 0x48 and the outer is 0x49, the latter unverified until procurement. Each sensing package is pressure-held to a metal window through K08. Integral flex tails eliminate separate interconnect BOM lines.
- **K08 thermal pads:** two 6 x 6 x 0.3 mm electrically insulating silicone thermal-interface sheets. They are not skin adhesive and carry no structural retention load.
- **K06 power module:** one finished purchased 100 mAh module containing the protected LiPo pack, series PPTC, pack-coupled thermal cut-off, leads and connector, never a loose or coin cell. Treating it as one component requires a supplier to deliver that complete module; separately sourced loose parts would not satisfy this architecture without a revised BOM. The cradle allows 20–25 mm length.
- The PPTC is assumed 100 mA hold and the one-shot cut-off 50 °C. Both act without firmware, but only the powered fault trials establish their coordination. All conductors stay wholly inside B1/B2 and never become a wearable cord. Flex/lead strain relief is checked in the assembly image and physically after manufacture.

### B3 — Textile pocket interface

- **K10 pocket/flap:** a sewn cotton/elastane knit pocket on the outside ankle, represented as one simplified textile component. Its flat, unstretched clear length and width are each 2 mm greater than the pod. The 8 mm flap tucks into an integral sewn retaining channel with no button, magnet, cord or loose closure. The +x seam closes over USB; the opposite opening is used only to remove the whole pod. One thin fabric layer covers the window.
- The textile is not cut on the listed mechanical workstations. Sewing and textile procurement are therefore external/manual operations. Seam stretch, pressure and migration are not inferred from the rigid CAD model; an instrumented ankle-form trial is mandatory before any child evaluation.

## Electronics

| Device | Name | Sits in | Rail | Typical mA | Peak mA | Note |
|---|---|---|---|---|---|---|
| E01 | XIAO nRF52840 controller and charger | K04 BLE controller with 50 mA charger | sys_3v3 | 0.55 | 20 | Board dimensions and 50 mA default charger from guidelines-baby-sock-sensor.md [X]. CircuitPython/BLE average and peak are conservative unverified design assumptions; 100 mA charger selection is forbidden. |
| E02 | USB-C off-body charging inlet | K04 BLE controller with 50 mA charger | – | 0 | 0 | Receptacle integral to the controller board; use only a finished certified USB supply with the pod removed from the sock. |
| E03 | 100 mAh protected power module | K06 Protected 100 mAh power module | – | 0 | 0 | One finished purchased module containing protected pack, PPTC, thermal cut-off, leads and connector; 20 x 12 x 4 to 25 x 12 x 4 mm and nominal 3.7 V are unverified procurement parameters. No loose cell. |
| E04 | 100 mA hold series PPTC inside power module | K06 Protected 100 mAh power module | bat_3v7 | 0 | 0 | Series battery-line current protection independent of firmware; hold/trip rating is an unverified assumption requiring the powered fault trial. |
| E05 | 50 °C series thermal cut-off inside power module | K06 Protected 100 mAh power module | bat_3v7 | 0 | 0 | One-shot software-independent cut-off thermally coupled to the pack; rating is an unverified assumption. Device presence alone does not prove fault surface temperature. |
| E06 | Inner TMP117 foot-window sensor | K05 TMP117 flex sensor module | sys_3v3 | 0.05 | 2 | I2C address 0x48 and typical bare-device accuracy from guidelines-baby-sock-sensor.md [T]. Duty-cycle average, peak and flex-module dimensions are unverified assumptions. |
| E07 | Outer TMP117 ambient-compensation sensor | K05 TMP117 flex sensor module | sys_3v3 | 0.05 | 2 | Second identical module on the same I2C bus at address 0x49; address configurability, duty-cycle currents and compensation coefficients are unverified until procurement and A-38 calibration. |
| E08 | 125 mA electronic overcurrent cut-off | K06 Protected 100 mAh power module | bat_3v7 | 0 | 0 | Two-terminal series electronic cut-off integral to finished K06; nominal 125 mA threshold, procured trip threshold 100 to 150 mA and interruption within 1 s for a 100 to 200 mA fault, independent of firmware. Normal controller/sensor peak is about 25 mA and charge current is 50 mA. Threshold, trip time, quiescent current, voltage drop, reset behaviour and fault coordination are unverified until supplier data-sheet review and powered trials. |
| E09 | 45 °C pack/controller thermal cut-off | K06 Protected 100 mAh power module | bat_3v7 | 0 | 0 | One-shot series thermal cut-off integral to finished K06, opening at no more than 45 °C and thermally coupled to both pack and controller by an electrically insulated thermal link. The existing pack-coupled 50 °C cut-off remains a backup. Rating, tolerance, coupling and opening time are unverified until supplier data-sheet review and powered thermal-fault trials. |

| Signal | Kind | Pin | Device | Meaning |
|---|---|---|---|---|
| `temp_sda` | I2C | D4 | E06 | Shared I2C data to inner TMP117 at 0x48; D4/SDA assignment from guidelines-baby-sock-sensor.md [X]. |
| `temp_scl` | I2C | D5 | E06 | Shared I2C clock to inner TMP117; D5/SCL assignment from guidelines-baby-sock-sensor.md [X]. |
| `ambient_sda` | I2C | D4 | E07 | Same I2C data bus, outer TMP117 at 0x49; shared bus pins are intentional. |
| `ambient_scl` | I2C | D5 | E07 | Same I2C clock bus for the outer compensation sensor. |

Three rails are used: USB 5 V only for off-body charging, nominal 3.7 V battery, and regulated 3.3 V logic. The normal average logic load is 0.65 mA and the simultaneous peak budget is 24 mA against an assumed 50 mA rail. The energy-based runtime estimate is 146.7 h, or 73.3 h with an explicit additional factor-of-two margin; the circuit test must report at least 48 h and at least 20 % peak reserve. All currents not directly sourced in the knowledge base are marked unverified.

Protection is layered inside finished module K06: the pack contains its own protection circuit, its series PPTC limits battery-line current and its series thermal cut-off opens on excessive pack temperature. The charger remains at 50 mA. USB power inhibits measurement in software, but the primary no-charging-on-baby barrier is mechanical: the pocket covers the connector until the pod is removed. No rail exceeds 5 V DC. Circuit tests trace both closed and forbidden paths in operate and charge states.

The Raspberry Pi and its certified supply are intentionally outside this circuit and bill of materials. Their mechanical placement and mains safety belong to the existing finished products, not to a loose new mains assembly.

## Software

The pod has two principal operating modes, **operate** and **charge**. In operate it samples, validates, classifies warm-up/contact and advertises. In charge, USB may power the controller and sensor rail, but firmware does not sample or produce comfort decisions and reports charging/not measuring. The station adds **warming up**, **on foot**, **off foot**, **sensor fault**, **no connection** and persistent **cool-foot check** or **warm-foot check** presentation states. Only valid, fresh, settled on-foot data start the 15 min decision timers.

Every invalid or uncertain path fails toward an explicit unavailable/fault state rather than reassurance. I2C failure advertises sensor fault. The adult explicitly starts and ends a fitting session; absolute low temperature alone never means off-foot, while an abrupt step or unstable contact inhibits decisions. Fresh charge/fault heartbeats prove liveness but not valid temperature. Exact radio duplicates are deduplicated without becoming faults. No fresh heartbeat for 180 s produces no connection. Network loss prevents fresh push service; a timestamped watchdog in an already loaded phone page detects station loss and cannot show all fine. Invalid settings restore safe defaults and reset active timers; push defaults off. Messages show a trend and ask the adult to feel the chest/back of the neck, without stating that the baby is definitely too cold.

| Setting | Meaning | Value | start | end |
|---|---|---|---|---|
| `sample_interval_s` | Pod temperature sampling period; changing it requires runtime recalculation | 10 s | 5 | 60 |
| `warmup_min` | Contact settling period before comfort decisions | 15 min | 5 | 30 |
| `contact_step_c` | Abrupt change within 60 s that marks contact uncertain; absolute low temperature is not an off-foot cutoff | 3 °C | 1 | 6 |
| `ble_advertising_interval_s` | Pod advertisement/heartbeat period used in the runtime budget; changing it requires current re-measurement | 2 s | 1 | 10 |
| `ble_tx_power_dbm` | Nominal BLE transmit power, unverified for runtime until measured | 0 dBm | -20 | 4 |
| `cool_threshold_c` | Persistent cool-foot notice threshold; assumed, not clinically established | 28 °C | 24 | 32 |
| `warm_threshold_c` | Persistent warm-foot check threshold; assumed, not clinically established | 36.5 °C | 35 | 38 |
| `message_delay_min` | Continuous in-band time before a comfort-check notice | 15 min | 5 | 60 |
| `stale_after_s` | Maximum valid-reading age before no connection; default follows the knowledge base | 180 s | 60 | 600 |
| `push_enabled` | 0 disables ntfy push; 1 enables it only with a user-entered topic and no personal name | 0  | 0 | 1 |

## Parameters

| Name | Meaning | Value | start | end | Unit |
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

## Assumptions and open points

- Values identified as framework assumptions in `guidelines-baby-sock-sensor.md` remain assumptions: target envelope, pocket arrangement, thresholds, delays and printer envelope. The user's fixed architectural limits are the small build, at most three subassemblies and approximately ten parts.
- The small-parts cylinder diameter of 31.7 mm is unverified in the knowledge base. Confirm the applicable gauge and physically test the closed pod and every component that could become accessible after impact, screw/seam failure or misuse.
- Procure and measure the actual two TMP117 flex modules, complete protected power module, USB overhang and screws. Replace estimated module dimensions, densities and masses, then repeat fit and mass checks. No parts library was available at `/parts`.
- Measure real CircuitPython/BLE current over the implemented duty cycle and real pack capacity/temperature behaviour. The 48 h result is virtual until then. Real radio range and phone notification delivery also require device trials.
- Validate normal FEM assumptions against measured power and material data. Independently perform the powered short, stalled-charger and local-heating trials against the assumed 48 °C/10 s screening target; the normal 38 °C result is not a fault-safety result and protection-device count alone proves nothing.
- Verify sweat/saliva/wipe ingress, screw torque/pull-out, tether tear, 100-cycle tuck-flap retention, worst-fit USB insertion, snag/impact behaviour and cleaning. Print porosity, textile deformation and gasket ageing are not visible in nominal CAD.
- No sourced infant ankle size, textile law or safe contact-pressure limit is available. Define the intended sock size and test the actual pocket on an instrumented physical ankle form. Skin irritation and comfort cannot be qualified virtually, and no child trial follows from this concept stage.
- The TMP117's typical bare-device accuracy does not guarantee assembled accuracy through fabric. Validate inner/outer compensation over the full room-temperature, fabric-thickness and contact matrix. If ±0.3 °C cannot be demonstrated, disable absolute cool/warm thresholds rather than present uncompensated readings as foot temperature.
- `machine_park.yaml` is explicitly sample data (`example: true`). Only external printing, assembly and inspection are relevant to the made housing; no real workstation qualification is claimed.
- The product instructions and phone page must retain the FDA-related warning summarised in `guidelines-baby-sock-sensor.md`: false alarms, missed events and false reassurance are possible; this product is not authorised as a medical infant monitor and does not prevent SIDS.
