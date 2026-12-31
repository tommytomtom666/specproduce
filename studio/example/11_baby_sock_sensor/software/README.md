# Sock pod: installation and use

**Comfort indicator, only for use while an adult is nearby. Not a medical device and not a baby monitor. It does not
prevent SIDS (sudden infant death). Always check the chest or the back of the neck. False alarms, missed events and
false reassurance are possible.** Never charge the pod on the baby. Do not use it on a child before the physical tests
in the specification have been passed.

There are two programs in this folder. The **pod** measures and sends its reading by Bluetooth. The **station**
(Raspberry Pi in the room, at least 1 m from the cot) receives it, decides, and shows a page on the iPhone.

Steps, commands and versions marked **(unverified)** could not be tried out on real devices.

## What you need

- the pod **with the lid still off** and a USB data cable (some cables only charge). The reset button is on the
  controller board and cannot be reached once the lid is closed, so step 2 comes before closing it
- a Raspberry Pi with Bluetooth and Wi-Fi in its own case, with its own certified power supply
- a computer, and an iPhone in the same Wi-Fi

## 1. Wiring of the pod

This is for checking while the lid is off. Wiring list: `/circuit.json`, W01 to W29. The commissioning list is there
too. **It does not mention the program yet, so add these steps to it:**

| When | What |
|---|---|
| After item 3 (USB voltages measured, sensors and battery not connected) | Step 2 of this guide: CircuitPython, first program, restart without the button |
| During item 5 (USB and charging) | Set up the station first (step 4). The page must say "Charging / not measuring" with the computer and with your plain charger, also when the battery is full. After unplugging, "The pod has no valid calibration" is correct; "The pod cannot tell whether it is charging" is a defect: leave the lid off |
| After the last item | Close and screw the lid. Plug in USB once more: the drive `CIRCUITPY` must appear |

| From the controller | To the inner sensor (0x48) | To the outer sensor (0x49) |
|---|---|---|
| 3V3 | VCC | VCC and ADD0 |
| GND | GND and ADD0 | GND |
| D4 | SDA | SDA |
| D5 | SCL | SCL |

One 4.7 kOhm resistor each from D4 and D5 to 3V3. The power module goes to BAT (red) and GND (black). Leave the pin
that selects 100 mA charging unconnected: only 50 mA is permitted.

## 2. First program on the pod, before the lid is closed

1. The lid is off, sensors and battery module are not connected yet. Download CircuitPython version 9 or newer for
   the exact controller board from circuitpython.org (unverified). It is a file ending in `.uf2`. No further library is needed.
2. Connect the controller to the computer. Press the small reset button on the controller board next to the USB
   socket twice quickly, with something that does not conduct. A drive appears. Copy the `.uf2` file to it.
   After a moment a drive named `CIRCUITPY` appears.
3. In a terminal in this folder: `sh install_pod.sh /Volumes/CIRCUITPY` (Mac; on Linux usually `/media/NAME/CIRCUITPY`).
   Without a terminal, copy by hand: `board.py` **as `podboard.py`**, `settings.py`, `protocol.py`, `contact.py`,
   `pod.py`, `hardware.py`, `calibration.json` (if there is one) and last `main.py` **as `code.py`**.
4. Check now that the pod can be updated without the button, as in "8. Update", part "CircuitPython on the closed
   pod". Then repeat step 2.3.
5. Eject the drive, then unplug. Continue with item 4 of the commissioning list: sensors, battery, charge display.
6. Close and screw the lid only when all of that works. From here on everything goes through the USB socket.

## 3. Calibration: without it there are no foot readings

Until requirement A-38 is proven, the pod deliberately reports **Sensor fault: The pod has no valid calibration**.
Do not make up numbers.

1. Measure the complete pod against a traceable reference: 25, 32 and 37 °C surface; 16, 20 and 25 °C room; 0.5 and
   1.2 mm fabric; loosest and tightest contact. That is 36 measurements, each after settling. The raw values of both
   sensors are on the phone page under "Technical data" (do steps 2 and 4 first).
2. Enter them in a table `measurements.csv` with this first line:
   `target_c,room_c,fabric_mm,contact,inner_c,outer_c,reference_c` (contact is `min` or `max`, decimal point).
3. `python3 calibrate.py measurements.csv calibration.json`. If the largest error is above 0.3 °C, no file is written.
4. Repeat step 2.3 through the USB socket. The lid stays closed.

## 4. Station

1. Write "Raspberry Pi OS Lite (64-bit)" to the memory card with the program Raspberry Pi Imager. In its settings
   enter user, Wi-Fi and SSH. (unverified: current names in the Imager)
2. Copy this folder to the Raspberry Pi, for example `scp -r software NAME@ADDRESS:`, then `ssh NAME@ADDRESS`.
3. `cd software && sudo sh install.sh` (unverified). The script asks for a password for the phone page; there is none
   preset. It installs `python3-venv`, `bluez` and the library **bleak** (`pip install bleak`, version unverified) and
   sets up a service that starts by itself after a power cut.
4. Open the address shown at the end in Safari and log in. For quick access: Share, Add to Home Screen.
5. Enter the pod's four characters from "Technical data" as `POD_ID=` in the station file
   (`sudo nano /etc/sock-station/station.env`), then `sudo systemctl restart sock-station`. Otherwise the station
   accepts the first pod it hears.

The page is unencrypted and meant only for your own Wi-Fi. Use a password you use nowhere else and never forward the
port in the router. Bluetooth packets are not signed: someone nearby could imitate a pod.

### Push messages (optional, off by default)

The message goes through the server you enter. It contains only state and temperature.

1. Create a random topic: `python3 -c "import secrets; print(secrets.token_hex(16))"`. Names are rejected.
2. Subscribe to this topic in the ntfy app.
3. Enter the full address in `station.env`: `NTFY_TOPIC=https://SERVER/TOPIC`. Restart the service.
4. On the page set "Push messages" to 1.

## 5. Daily use

1. Put the pod into the pocket, close the flap, check the fit, press **Pod is fitted**.
2. For 15 minutes the page says "Warming up". A quick rise in temperature after fitting starts this time again.
3. Before taking it off press **Pod taken off**. If you forget, the cooling is recognised and "Contact uncertain"
   appears after some minutes: at more than 3 °C (setting "Temperature jump") within 10 min, or at more than 1 °C
   within 30 min while inner and outer sensor converge. In the simulation this came before any cool notice for rooms
   from 16 to 25 °C and a "Notice after" of 9 min or more. With a shorter setting, or in a room nearly as warm as the
   foot, a cool notice can appear although the pod is off.

| Page | Meaning |
|---|---|
| Measuring on the foot | Fresh reading. It says nothing about how the baby is. |
| Cool foot / Warm foot: please check | Outside the set range for 15 min. Feel the chest or the back of the neck. |
| Contact uncertain | The temperature jumped or fell: the pod may be off, the foot may be cooling fast, or the pod was warmer than the foot when fitted. **No more notices until you check and press "Pod is fitted" again.** |
| Fitting not confirmed | After every restart of the station. Also no notices. |
| Off foot, Charging / not measuring | No measurement on the foot. |
| Sensor fault | See the message. Check on the baby directly. |
| No connection | No reading for 3 minutes, or the page has not reached the station for 30 s. |

A page open in the background does not run, and a locked iPhone shows no notice. If the station or its power fails, no
push can be sent.

## 6. Check that it works (without a baby)

1. Pod on the table, "Pod is fitted": "Warming up" appears, and later "Measuring on the foot".
2. Warm the window with your hand after the warm-up: "Contact uncertain". Then hold the pod against something warm
   (about 32 °C), "Pod is fitted", wait for "Measuring on the foot", and lay it on the table without pressing anything:
   "Contact uncertain" must appear, not "Cool foot".
3. Plug in the USB cable: "Charging / not measuring" within a few seconds. **Do this with the computer and with the
   charger you will use, and look again when the battery is full.** The controller detects a plain charger only through
   signs that could not be checked. If the page shows a reading while a cable is plugged in, the program must be
   corrected. If it shows "The pod cannot tell whether it is charging", the controller does not let the program read
   the USB voltage. The pod then deliberately never measures. Do this check before closing the lid.
4. Take the pod out of range: "No connection" after 3 minutes.
5. Pull the plug of the station with the page open: "No connection" after 30 seconds.
6. For the notice, set "Notice after" to 5 min and use a surface below 28 °C. Then reset the value.

If something is wrong: `systemctl status sock-station` and `journalctl -u sock-station -n 50`. The log contains only
states, no temperatures and no passwords.

## 7. Settings

The comfort values are on the phone page. `sample_interval_s`, `ble_advertising_interval_s` and `ble_tx_power_dbm`
only apply on the pod: write them to a file `settings.json` on `CIRCUITPY`, for example `{"sample_interval_s": 20}`.
`warmup_min` and `contact_step_c` act on both sides, and the stricter one wins; enter changes there too. "No connection
after" must be at least twice the sampling interval. Permitted ranges are in `board.py`. A damaged file means defaults.

## 8. Update

- Station: copy the new folder and run `sudo sh install.sh` again. Password and settings are kept. To change the
  password, edit `station.env` and restart; all log-ins then end.
- Program on the pod: take it out of the sock, plug it into the computer, step 2.3. No button is needed.
- CircuitPython on the closed pod **(unverified)**: plug it into the computer, then in this folder
  `sh restart_pod.sh /dev/cu.usbmodem...` (Mac, `ls /dev/cu.*` shows the name; Linux usually `/dev/ttyACM0`).
  The bootloader drive appears. Copy the new `.uf2` file to it, wait for `CIRCUITPY`, then step 2.3.
  By hand with a serial terminal program: press Ctrl-C, then Enter, and within 40 seconds enter this line:
  `import microcontroller as m; m.on_next_reset(m.RunMode.UF2); m.reset()`
- Pod stuck: its watchdog restarts it after 40 seconds. If the computer still does not see it, repeat step 2.3 or the
  command above. If no USB connection appears at all, only opening the lid with a screwdriver and using the button
  helps. Pod out of the sock; afterwards check the seal and repeat the commissioning list.
- Tests on any computer: `python3 -m unittest discover -s tests`.
