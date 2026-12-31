"""Start. The same file runs on the pod (CircuitPython, there as code.py) and on the station (Raspberry Pi)."""
import sys
import time


def run_pod():
    import os
    import pod
    import settings
    from hardware import PodHardware

    hardware = PodHardware()
    settings.spec = hardware.spec
    try:
        values, problems = settings.load("/settings.json")
        if problems:
            print("Settings:", problems)
        coefficients = pod.calibration(settings.read_json("/calibration.json"))
        if coefficients is None:
            print("No valid calibration: the pod reports a sensor fault")
        device = pod.Pod(hardware, lambda: time.monotonic_ns() // 1000000, values, coefficients, os.urandom(1)[0])
        while True:
            time.sleep(device.step() / 1000)
    except Exception as error:
        print("Restart after", type(error), error)
        time.sleep(5)
        hardware.reset()


def run_station():
    import logging
    import os
    import threading
    import protocol
    from hardware import StationHardware
    from station import Station, load_secret
    from web import App, Server

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    log = logging.getLogger("station")
    folder = os.environ.get("STATE_DIRECTORY", ".")
    hardware = StationHardware()
    try:
        pod_id = int(os.environ["POD_ID"], 16) if os.environ.get("POD_ID") else None
        station = Station(time.monotonic, folder, hardware.post, os.environ.get("NTFY_TOPIC", ""), pod_id)
        app = App(station, os.environ.get("STATION_PASSWORD"), load_secret(folder), time.monotonic, time.time)
        server = Server(("0.0.0.0", int(os.environ.get("PORT", "8080"))), app)
    except ValueError as error:
        sys.exit("Check station.env: {}".format(error))

    def listen():
        while True:
            try:
                station.scan_started()
                hardware.scan(protocol.COMPANY, station.packet, station.keep_scanning)
            except Exception as error:
                station.scan_failed()
                log.warning("Bluetooth: %s", type(error).__name__)
                time.sleep(10)

    def push():
        while True:
            station.push_work()
            time.sleep(1)

    threads = [threading.Thread(target=t, daemon=True) for t in (listen, push, server.serve_forever)]
    for thread in threads:
        thread.start()
    hardware.notify("READY=1")
    while True:
        station.tick()
        if station.alive() and all(thread.is_alive() for thread in threads):
            hardware.notify("WATCHDOG=1")
        time.sleep(1)


if __name__ == "__main__":
    if sys.implementation.name == "circuitpython":
        run_pod()
    else:
        run_station()
