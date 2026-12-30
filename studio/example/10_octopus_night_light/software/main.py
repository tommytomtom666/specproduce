"""Octopus night light: starts everything and watches over the battery."""
import sys
import threading
import time
from pathlib import Path

from guard import Guard
from light import Light
from store import Store
from watch import Sound, Watch
from web import App, serve

FOLDER = Path("/var/lib/octopus")
PORT = 8443
PERIOD_S = 3


def assemble(hardware, clock, folder, password):
    store = Store(Path(folder) / "state.json")
    light, watch, sound = Light(hardware, store), Watch(hardware, clock), Sound(clock)
    guard = Guard(hardware, clock, store, light, watch, sound)
    return guard, App(guard, password, clock)


def listen(guard, hardware):
    """Own thread: passes the microphone on while somebody watches."""
    while True:
        try:
            if guard.watch.running:
                for piece in hardware.sound():
                    guard.sound.put(piece)
                    if not guard.watch.running:
                        break
        except Exception as e:   # the alarm for missing sound comes from the guard
            print(f"Microphone: {type(e).__name__}", file=sys.stderr)
        time.sleep(1)


def main():
    from hardware import Hardware
    hardware = Hardware()
    try:
        password = (FOLDER / "password").read_text(encoding="utf-8").strip()
    except OSError:
        password = ""   # nobody gets in, but the battery is still protected
        print("No password set: run set_password.py", file=sys.stderr)
    guard, app = assemble(hardware, time.monotonic, FOLDER, password)
    guard.step()   # protection first, network second
    threading.Thread(target=listen, args=(guard, hardware), daemon=True).start()
    server = None
    while True:
        guard.step()
        hardware.alive()   # only reached if the step above came to an end
        if not server:
            try:
                server = serve(app, PORT, FOLDER / "certificate.pem", FOLDER / "key.pem")
            except Exception as e:
                print(f"Page not available yet: {type(e).__name__}", file=sys.stderr)
        time.sleep(PERIOD_S)


if __name__ == "__main__":
    main()
