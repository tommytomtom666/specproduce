#!/bin/sh
# Copies the program to the pod:  sh install_pod.sh /path/to/CIRCUITPY
# board.py gets another name there, because CircuitPython has its own module "board".
# main.py is copied last and as code.py, because CircuitPython looks for code.py first.
set -eu
drive=${1:?Please give the path of the drive CIRCUITPY}
cd "$(dirname "$0")"
[ -d "$drive" ] || { echo "Drive not found: $drive"; exit 1; }
cp board.py "$drive/podboard.py"
cp settings.py protocol.py contact.py pod.py hardware.py "$drive/"
if [ -f calibration.json ]; then cp calibration.json "$drive/"; else echo "No calibration.json: the pod will report a sensor fault"; fi
cp main.py "$drive/code.py"
sync
echo "Done. Eject the drive before unplugging."
