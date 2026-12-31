"""The only file with device libraries. Nobody has run it on the real device yet, so it is kept thin.

PodHardware: CircuitPython on the controller. StationHardware: Raspberry Pi.
"""


class PodHardware:
    def __init__(self):
        import _bleio
        import board as pins          # the built-in CircuitPython module, not the file of this project
        import busio
        import digitalio
        import microcontroller
        import podboard as spec       # board.py of this project under its name on the pod
        import supervisor
        from watchdog import WatchDogMode

        self.spec = spec
        self.controller = microcontroller
        self.runtime = supervisor.runtime
        try:
            supervisor.disable_ble_workflow()     # otherwise CircuitPython advertises itself
        except AttributeError:
            pass
        self.busio = busio
        self.sda, self.scl = getattr(pins, spec.TEMP_SDA), getattr(pins, spec.TEMP_SCL)
        self.i2c = None
        self.radio = _bleio.adapter
        self.radio.enabled = True
        # The pin that selects 100 mA charging is deliberately never touched: 50 mA is the default.
        # usb_connected only sees a computer. For a plain charger there are two further signs, both unverified:
        # the charge pin (low while charging) and the VBUS bit in the register USBREGSTATUS.
        self.charge_pin = self.vbus = None
        if hasattr(pins, "CHARGE_STATUS"):
            self.charge_pin = digitalio.DigitalInOut(pins.CHARGE_STATUS)
            self.charge_pin.switch_to_input(pull=digitalio.Pull.UP)
        try:
            from memorymap import AddressRange
            self.vbus = AddressRange(start=0x40000438, length=4)
        except Exception:
            print("VBUS register not readable: the pod will report usb_unknown and not measure")
        self.watchdog = microcontroller.watchdog
        self.watchdog.timeout = 40
        self.watchdog.mode = WatchDogMode.RESET

    def pod_id(self):
        uid = self.controller.cpu.uid
        return uid[-1] << 8 | uid[-2]

    def usb_present(self):
        """Raises OSError if a cable cannot be excluded: with a full battery on a plain charger only VBUS shows it."""
        if self.runtime.usb_connected or (self.charge_pin is not None and not self.charge_pin.value):
            return True
        if self.vbus is None:
            raise OSError("VBUS unreadable")
        return bool(self.vbus[0:4][0] & 1)

    def read_word(self, address, register):
        """16 bits from a register, high byte first. Raises OSError or RuntimeError."""
        if self.i2c is None:
            self.i2c = self.busio.I2C(self.scl, self.sda, frequency=100000)
        if not self.i2c.try_lock():
            raise OSError("bus busy")
        data = bytearray(2)
        try:
            self.i2c.writeto_then_readfrom(address, bytes([register]), data)
        finally:
            self.i2c.unlock()
        return data[0] << 8 | data[1]

    def advertise(self, data, interval_s, tx_dbm):
        """Replaces the running advertisement. The new one is sent at once, then after interval_s."""
        self.radio.stop_advertising()
        self.radio.start_advertising(data, connectable=False, interval=interval_s, tx_power=tx_dbm)

    def feed_watchdog(self):
        self.watchdog.feed()

    def reset(self):
        self.controller.reset()


class StationHardware:
    def scan(self, company, on_data, keep_going):
        """Listens until keep_going() is false. Raises if the receiver is missing or switched off."""
        import asyncio
        from bleak import BleakScanner

        def found(_device, advertisement):
            data = advertisement.manufacturer_data.get(company)
            if data:
                on_data(bytes(data))

        async def listen():
            async with BleakScanner(found):
                while keep_going():
                    await asyncio.sleep(1)

        asyncio.run(listen())

    def post(self, address, text):
        from urllib.request import Request, urlopen
        with urlopen(Request(address, data=text.encode(), method="POST"), timeout=10):
            pass

    def notify(self, text):
        """Tells systemd that the program is alive."""
        import os
        import socket
        path = os.environ.get("NOTIFY_SOCKET")
        if path:
            with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as connection:
                connection.connect("\0" + path[1:] if path[0] == "@" else path)
                connection.send(text.encode())
