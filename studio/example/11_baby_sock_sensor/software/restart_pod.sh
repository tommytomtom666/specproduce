#!/bin/sh
# Restarts the closed pod into its bootloader without the reset button:  sh restart_pod.sh /dev/PORT
# Port: Mac /dev/cu.usbmodem..., Linux /dev/ttyACM0. Not tried on a real device yet.
# The command needs no file of this project on the pod, so it also works when the program there is damaged.
set -eu
port=${1:?Please give the serial port of the pod}
[ -c "$port" ] || { echo "Port not found: $port"; exit 1; }
command='import microcontroller as m; m.on_next_reset(m.RunMode.UF2); m.reset()'
exec 3<>"$port"
case "$(uname)" in
  Darwin) stty -f "$port" raw -echo 115200 ;;
  *) stty -F "$port" raw -echo 115200 ;;
esac
printf '\003\003' >&3          # Ctrl-C stops the program
sleep 2
printf '\r' >&3                # any key opens the command line
sleep 2
printf '%s\r' "$command" >&3   # within 40 s, otherwise the watchdog restarts the pod
sleep 1
echo "Done. The bootloader drive should appear within a few seconds."
