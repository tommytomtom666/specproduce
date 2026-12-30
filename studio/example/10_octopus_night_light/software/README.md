# Octopus night light

Night light, camera and microphone for the home network, with battery protection. The logic is tested with a simulated device. **On a real Raspberry Pi it has not run yet**, so go through the checks below before you use it.

It is a homemade device. It does not replace supervision or a certified baby monitor. The alarm on the phone only works while the page is open and the screen is on.

## What you need
- Finished device, wired according to `wiring.csv`, with all measurements from the list *Commissioning* passed
- microSD card with 8 GB or more, a computer with [Raspberry Pi Imager](https://www.raspberrypi.com/software/)

## Installation
1. In Raspberry Pi Imager choose *Raspberry Pi Zero 2 W* and *Raspberry Pi OS Lite (64-bit)*. In the settings enter the name `octopus`, your user name with password, your WiFi, and switch on SSH.
2. Put the card into the Raspberry Pi and switch the device on. The first start takes a few minutes.
3. On the computer, in the folder that contains `software`, copy the program and log in:
   ```
   scp -r software octopus.local:
   ssh octopus.local
   ```
4. Install. The script asks for the password of the page at the end:
   ```
   cd software
   sudo bash install.sh
   sudo reboot
   ```
5. Open `https://octopus.local:8443` on the phone. The browser warns once, because the certificate comes from the device itself and not from an authority. Accept it only in your own WiFi.

## Check that it works
| Check | Expected |
|---|---|
| `systemctl status octopus` | active (running) |
| `cat /sys/bus/w1/devices/28-*/temperature` | about 22000 for 22 °C |
| `rpicam-hello --list-cameras` | one camera, imx708 |
| `arecord -l` | one sound card |
| Move the light slider | the light follows without flicker |
| Hold the sensor between two fingers | the temperature on the page rises |
| Pull the plug of the sensor | alarm on the page within seconds, shutdown after 10 minutes |
| Warm the sensor to 50 °C with a hair dryer, away from the battery pack | alarm at 47 °C, shutdown at 50 °C |
| Switch the WiFi of the phone off | alarm on the page after 10 s |

If there is no sound card, compare the name of the overlay in `/boot/firmware/config.txt` with the description of your microphone board. Overlay names, sound card number and PWM path have not been checked on a device.

## In use
- After every full charge press *Pack was fully charged*. The battery cannot be measured, the program counts the hours.
- Switching off with the switch is allowed, the program writes seldom and safely.
- After an automatic shutdown: switch off, find the cause, let it cool down, switch on again.

## Update and password
Copy the new folder and call `sudo bash install.sh` again, password and settings stay. New password: `sudo -u octopus python3 /opt/octopus/set_password.py`, then `sudo systemctl restart octopus`.

## Structure
`guard.py` protects the battery, `watch.py` picture and sound, `light.py` the light, `web.py` and `page.html` the page, `hardware.py` everything that touches the device. `board.py` holds pins and limits, SpecProduce writes it from the specification.
Tests: `python3 -m unittest discover -s tests` with this folder in `PYTHONPATH`.
