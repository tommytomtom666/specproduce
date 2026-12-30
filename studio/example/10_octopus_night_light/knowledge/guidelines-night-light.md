# Baby night light with camera: basics and framework

## Framework for this design
The user specified: baby night light, octopus shape, cute, battery, Raspberry Pi, camera, microphone, 3D printable. Everything else in this section was assumed by Claude, none of it is a specification of the user.
- Stands on a shelf or chest of drawers, not in the cot and not within reach of the baby. It is not a toy.
- About 160 to 200 mm across the arms and 150 to 200 mm high, mass below 1 kg.
- FDM printer with a build volume of 220 x 220 x 250 mm, 0.4 mm nozzle, PETG for structure and an opaque white or translucent PETG for the diffuser. Wall at least 2 mm, clearance between joined printed parts 0.3 mm, overhangs up to 45 degrees, few supports, one flat print face per part.
- Runtime at least 10 hours at night with light and camera on.
- Battery: a finished, tested USB power bank or protected battery pack of about 10 Ah (about 37 Wh), no loose lithium cells. Size of the pack is a parameter. It is charged outside the baby's sleeping time.
- The arms are soft and rounded in shape but printed as rigid parts. No thin tips.

## Technical values with source
- Raspberry Pi Zero 2 W: about 65 x 30 mm, camera connector 22 pins with 0.5 mm pitch, so it needs the narrow camera cable. Two micro-USB sockets. [P]
- Its power at 5 V: about 0.4 to 0.6 W idle, WiFi under load about 0.9 W more on average, short peaks up to about 1.4 A under full stress. [C] Camera with video stream about 0.7 W more (single reader comment, unverified). [C]
- Camera Module 3: 25 x 24 x 11.5 mm, Wide version 12.4 mm high. Field of view of the Wide version 102 degrees horizontal and 67 degrees vertical, sharp from 50 mm. The NoIR version sees in the dark with infrared light. Hole diameter 2.2 mm. [K]
- Hole positions of Pi and camera, and the sizes of microphone, LED board, switch and charging port are not given here. Mark them as unverified and make them parameters.

Sources: [P] https://www.raspberrypi.com/documentation/computers/zero.html
[C] https://www.cnx-software.com/2021/12/09/raspberry-pi-zero-2-w-power-consumption/
[K] https://cdn.sparkfun.com/assets/c/b/3/a/1/Camera_Module_3_Product_Brief.pdf
[B] Swiss Federal Office of Public Health, https://www.bag.admin.ch/dam/en/sd-web/rZQovqJEbzfC/Fact%20sheet%20Baby%20monitor.pdf
[L] https://www.babylist.com/hello-baby/baby-monitor-safety

## Safety
- Place it at least 1 m from the cot [B], cables at least 3 feet (0.91 m) from every part of it [L]. Put this on the design as a marking or into the instructions, and check that the camera sees a 1200 x 600 mm mattress from there.
- No detachable small parts: eyes, mouth and suckers are part of the housing or are held from inside. No outer part that comes off without a tool may fit into a cylinder of 31.7 mm diameter (small parts test, value from memory, unverified).
- Battery compartment and housing only open with a tool, screws stay captive.
- Heat: assume 25 degrees C room temperature. Design targets assumed by Claude: outer surface at most 40 degrees C, battery at most 45 degrees C. Openings for ventilation are too narrow for a child's finger and sit so that a blanket or a fabric on top cannot close all of them.
- No sharp edges, outer radii at least 2 mm. Openings that a finger could get stuck in are avoided.
- Light: warm white or amber, dimmable, no direct view of the LED.
- The camera has a mechanical cover or a clearly visible sign that it is on. Pictures and sound stay in the home network.
- This is a design for personal use. It has not been tested against a standard and does not replace supervision of the baby.
