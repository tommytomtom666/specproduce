"""The only module that touches the device. Written from the documentation of the libraries, never run on a real Raspberry Pi so far.

Needs: python3-gpiozero, python3-lgpio, python3-picamera2, alsa-utils. In /boot/firmware/config.txt (install.sh enters it):
  dtoverlay=w1-gpio,gpiopin=4               temperature sensor
  dtoverlay=pwm,pin=12,func=4               light, hardware PWM without flicker
  dtoverlay=googlevoicehat-soundcard        I2S microphone on GPIO18 to 20
"""
import glob
import io
import os
import socket
import subprocess
import threading
import time
from pathlib import Path

import board

PWM_CHANNEL = {"GPIO12": 0, "GPIO13": 1}[board.LIGHT]
PWM_NS = 100_000   # 10 kHz: neither eye nor camera see it


class Hardware:
    """Every part is set up when it is first needed. If one is broken, the others go on."""

    def __init__(self):
        self.infrared = self.pwm = self.camera = None
        self.frames = Frames()

    def read_temperature(self):
        """°C. Raises an error if the sensor does not answer."""
        return int(Path(glob.glob("/sys/bus/w1/devices/28-*/temperature")[0]).read_text()) / 1000

    def set_light(self, share):
        """0 to 1."""
        if not self.pwm:
            chip = Path("/sys/class/pwm/pwmchip0")
            pwm = chip / f"pwm{PWM_CHANNEL}"
            if not pwm.exists():
                (chip / "export").write_text(str(PWM_CHANNEL))
                time.sleep(0.3)   # until the access rights are set
            (pwm / "period").write_text(str(PWM_NS))
            (pwm / "duty_cycle").write_text("0")
            (pwm / "enable").write_text("1")
            self.pwm = pwm
        if board.LIGHT in board.ACTIVE_LOW:
            share = 1 - share
        (self.pwm / "duty_cycle").write_text(str(round(share * PWM_NS)))

    def set_infrared(self, on):
        if not self.infrared:
            from gpiozero import DigitalOutputDevice
            self.infrared = DigitalOutputDevice(board.INFRARED, active_high=board.INFRARED not in board.ACTIVE_LOW, initial_value=False)
        self.infrared.value = bool(on)

    def start_camera(self):
        from picamera2 import Picamera2
        from picamera2.encoders import MJPEGEncoder
        from picamera2.outputs import FileOutput
        self.camera = Picamera2()
        # sensor mode with the whole field of view, focus fixed at 1 m
        self.camera.configure(self.camera.create_video_configuration(main={"size": (640, 360)}, sensor={"output_size": (2304, 1296), "bit_depth": 10}, controls={"FrameRate": 10, "AfMode": 0, "LensPosition": 1.0}))
        self.camera.start_recording(MJPEGEncoder(bitrate=3_000_000), FileOutput(self.frames))

    def stop_camera(self):
        camera, self.camera = self.camera, None
        if camera:
            try:
                camera.stop_recording()
            finally:
                camera.close()

    def picture(self):
        """(number, JPEG) of the newest picture."""
        with self.frames.lock:
            return self.frames.number, self.frames.jpeg

    def sound(self):
        """Pieces of 0.1 s, 16 bit, one channel, 16 kHz."""
        job = subprocess.Popen(["arecord", "-q", "-D", "plughw:0", "-f", "S16_LE", "-r", "16000", "-c", "1", "-t", "raw"], stdout=subprocess.PIPE)
        try:
            while piece := job.stdout.read(3200):
                yield piece
        finally:
            job.kill()
            job.wait()

    def shutdown(self):
        subprocess.Popen(["sudo", "-n", "/usr/bin/systemctl", "poweroff"])

    def alive(self):
        """Tells systemd that the protection loop runs. If this stops for 30 s, systemd restarts the program."""
        if address := os.environ.get("NOTIFY_SOCKET"):
            with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as s:
                s.connect("\0" + address[1:] if address[0] == "@" else address)
                s.send(b"READY=1\nWATCHDOG=1")


class Frames(io.BufferedIOBase):
    """Keeps only the newest picture, in memory."""

    def __init__(self):
        self.lock, self.number, self.jpeg = threading.Lock(), 0, b""

    def writable(self):
        return True

    def write(self, data):
        with self.lock:
            self.number, self.jpeg = self.number + 1, bytes(data)
        return len(data)
