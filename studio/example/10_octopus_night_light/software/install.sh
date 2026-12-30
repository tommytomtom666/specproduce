#!/bin/bash
# Installs the program on the Raspberry Pi. Call it in this folder: sudo bash install.sh
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Please call with sudo."; exit 1; }
cd "$(dirname "$0")"

apt-get update
apt-get install -y --no-install-recommends python3-gpiozero python3-lgpio python3-picamera2 alsa-utils openssl

id octopus >/dev/null 2>&1 || useradd --system --home-dir /var/lib/octopus --shell /usr/sbin/nologin octopus
install -d -o octopus -g octopus -m 700 /var/lib/octopus
install -d /opt/octopus
install -m 644 ./*.py page.html /opt/octopus/

# Sensor, light and microphone. A line that is already there stays
config=/boot/firmware/config.txt
for line in "dtoverlay=w1-gpio,gpiopin=4" "dtoverlay=pwm,pin=12,func=4" "dtoverlay=googlevoicehat-soundcard"; do
  grep -qxF "$line" "$config" || echo "$line" >> "$config"
done
sed -i 's/^dtparam=audio=on/#dtparam=audio=on/' "$config"   # the built-in sound output would use the same PWM

# The program may switch the computer off, nothing else. PWM and GPIO belong to the group gpio on Raspberry Pi OS
echo 'octopus ALL=(root) NOPASSWD: /usr/bin/systemctl poweroff' > /etc/sudoers.d/octopus
chmod 440 /etc/sudoers.d/octopus
visudo -cf /etc/sudoers.d/octopus

# Certificate of its own, so that nobody in the WiFi can listen in
if [ ! -f /var/lib/octopus/key.pem ]; then
  openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:prime256v1 -nodes -days 3650 -subj "/CN=$(hostname).local" \
    -addext "subjectAltName=DNS:$(hostname).local" -keyout /var/lib/octopus/key.pem -out /var/lib/octopus/certificate.pem
  chown octopus:octopus /var/lib/octopus/*.pem
  chmod 600 /var/lib/octopus/key.pem
fi

install -m 644 octopus.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable octopus
[ -f /var/lib/octopus/password ] || sudo -u octopus python3 /opt/octopus/set_password.py
echo "Done. Restart with: sudo reboot. Then open https://$(hostname).local:8443 on the phone."
