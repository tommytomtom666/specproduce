#!/bin/sh
# Installs or updates the station on the Raspberry Pi:  sudo sh install.sh
# Not run on a real Raspberry Pi yet.
set -eu
[ "$(id -u)" = 0 ] || { echo "Please start with: sudo sh install.sh"; exit 1; }
cd "$(dirname "$0")"
target=/opt/sock-station
env=/etc/sock-station/station.env

apt-get update
apt-get install -y python3 python3-venv bluez
id sockpod >/dev/null 2>&1 || useradd --system --no-create-home --shell /usr/sbin/nologin sockpod
mkdir -p "$target" /etc/sock-station
cp board.py settings.py protocol.py contact.py monitor.py push.py page.py station.py web.py hardware.py main.py "$target/"
[ -x "$target/venv/bin/python" ] || python3 -m venv "$target/venv"
"$target/venv/bin/pip" install bleak

if [ ! -f "$env" ]; then
    trap 'stty echo 2>/dev/null || true' EXIT
    while :; do
        printf "New password for the phone page (at least 10 letters and digits): "
        stty -echo; read -r password; stty echo; echo
        case "$password" in
            *[!A-Za-z0-9]*) echo "Only letters and digits, please." ;;
            ??????????*) break ;;
            *) echo "Too short." ;;
        esac
    done
    umask 077
    {
        echo "STATION_PASSWORD=$password"
        echo "# Optional push: full address, https://SERVER/ and 32 random hexadecimal digits. Never a name."
        echo "NTFY_TOPIC="
        echo "# Four characters from 'Technical data' on the page. Then no other pod is accepted."
        echo "POD_ID="
    } > "$env"
fi

cp sock-station.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable sock-station
systemctl restart sock-station
sleep 3
systemctl --no-pager status sock-station || true
echo "Page for the iPhone: http://$(hostname -I | cut -d' ' -f1):8080"
