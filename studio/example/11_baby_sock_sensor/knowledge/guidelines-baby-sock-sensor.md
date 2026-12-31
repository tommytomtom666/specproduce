# Baby sock temperature sensor: basics and framework

## Framework for this design
The user specified: a sensor worn on a child's foot, it measures temperature, a phone says whether the baby is too cold, possibly integrated into socks.
Everything else in this section was assumed by Claude, none of it is a specification of the user.
- Two pieces: a flat, smooth sensor pod and a normal sock with a sewn-on pocket on the outside of the ankle. The pod goes into the pocket, the pocket is closed with a flap. The sock is washed without the pod.
- The sock itself is a textile part. In the model it appears only as a simplified pocket (component of the assembly), it is not made on a machine.
- Target size of the pod about 42 x 36 x 12 mm, mass at most 15 g. The pod touches the sock fabric with a flat temperature window, the skin is on the other side of one thin layer of fabric.
- Printed parts: PA12 (MJF or SLS) or PETG by FDM, wall at least 1.2 mm, clearance between joined parts 0.2 mm, printer 220 x 220 x 250 mm.
- Phone: The phone is an iPhone. Safari on iOS offers no Web Bluetooth, so a web page cannot talk to the pod directly.
  Concept: the pod sends its reading by Bluetooth Low Energy advertising. An existing Raspberry Pi in its own purchased case with its own certified power supply stands in the room, at least 1 m from the cot,
  receives it, decides, serves a simple phone page in the home network and can send a push message to the phone.
  The Raspberry Pi is not part of the housing, the circuit or the bill of materials of this design. Its program is part of the software.
- Software in two halves: a small program on the pod (CircuitPython) that measures, checks the sensor and advertises, and the station program on the Raspberry Pi (standard Python) with the decision logic, phone page and push message.
  Push goes to a topic address the user enters (ntfy protocol). It is off by default and never contains a name. All decision logic is tested with a simulated device.

## Technical values with source
- Controller board Seeed XIAO nRF52840: 21 x 17.8 mm, about 5 mm high with USB-C (height unverified). Bluetooth LE, charger chip BQ25101 on the board, charge current 50 mA by default, 100 mA selectable. I2C on D4 (SDA) and D5 (SCL). Standby below 5 microamps according to the maker, reached with Arduino, with CircuitPython expect more (unverified, calculate with a margin). CircuitPython available. [X]
- Temperature sensor TMP117: supply 1.7 to 5.5 V, accuracy 0.1 degrees C typical range around body temperature, I2C address 0x48. As small finished breakout or flex board, board size is unverified and a parameter. [T]
- Battery: finished lithium polymer pack with its own protection circuit, at least 100 mAh, about 20 x 12 x 4 mm to 30 x 12 x 4 mm (unverified, parameter). 100 mAh at the default 50 mA is a charge rate of 0.5 C.

## What foot temperature can and cannot say
- Hands and feet of a baby are usually cooler than the rest, which is normal. Whether a baby is too warm or too cold is checked at the chest or the back of the neck. Room temperature for sleep 16 to 20 degrees C. [L]
- In a study with newborns the foot was the only region where the vessels narrowed in a cooler environment. So the foot reacts early to cold, but a cool foot alone does not mean that the baby is freezing. [N]
- Consequence for the software: the message never says "your baby is too cold" as a fact. It says that the foot has been cool for some time and asks to feel the neck or chest. It shows the trend.
- No source with a fixed limit for foot skin temperature was found. Default values assumed by Claude, all adjustable: message below 28 degrees C for 15 minutes; note above 36.5 degrees C for 15 minutes, because overheating is the more serious risk during sleep.
- Too cold must not be reported while the sensor is not on the foot, warming up or lost. These states get their own message. No reading for 3 minutes means "no connection", never "all fine".

## Safety, this matters more than any function
- No loose cells and no button or coin cells: they are life-threatening when swallowed.
- Never charged on the baby. The USB port is only reachable when the pod is out of the pocket. In the state charge the pod does not measure and says so.
- Small parts: the closed pod must not fit into the small parts cylinder of 31.7 mm diameter (value from memory, unverified). So at least two of its outer dimensions are above 32 mm. No screw, lid or window may come off without a tool.
- Housing closed with screws or glued, battery not reachable, no openings except a USB port covered by the pocket, protected against saliva and sweat (seal or lid).
- Skin side: target at most 38 degrees C surface at 36 degrees C skin and 25 degrees C room in normal operation, assumed by Claude and stricter than general device limits. A fault of battery or charger must be cut off without software: protection circuit in the pack, a fuse or resettable fuse in the battery line and a thermal cut-out or NTC protection.
- No cable, cord or loop on the baby. Outer edges with a radius of at least 2 mm. The pocket must not constrict the ankle.
- Smooth, no magnet, no adhesive on the skin.
- The FDA warns against over-the-counter infant monitors that measure vital signs including body temperature without authorisation: false alarms, missed events, burns and skin reactions, false reassurance. No such device prevents sudden infant death. [F]
  So this is a comfort indicator for use while an adult is near, a home prototype, not a medical device and not a baby monitor. This has to be in the instructions and on the phone page.

Sources: [X] https://wiki.seeedstudio.com/XIAO_BLE/
[T] https://www.ti.com/product/tmp117
[L] https://www.lullabytrust.org.uk/safer-sleep-advice/room-temperature/
[N] https://pubmed.ncbi.nlm.nih.gov/7670239/
[F] https://fda.gov/medical-devices/safety-communications/do-not-use-unauthorized-infant-devices-monitoring-vital-signs-fda-safety-communication
