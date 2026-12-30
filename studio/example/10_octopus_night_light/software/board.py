"""Pins and settings, written by SpecProduce from the specification. Do not edit: the next build overwrites it."""

LIGHT = 'GPIO12'   # Brightness of the night light
INFRARED = 'GPIO23'   # Infrared light on and off
BATTERY_TEMPERATURE = 'GPIO4'   # Temperature of the battery pack
MICROPHONE_CLOCK = 'GPIO18'   # Bit clock of the microphone
MICROPHONE_WORD = 'GPIO19'   # Word clock of the microphone
MICROPHONE_DATA = 'GPIO20'   # Sound data
CAMERA = 'CSI'   # Picture, camera ribbon

ACTIVE_LOW = []

SETTINGS = {   # name: (value, min, max, unit)
    'warn_temperature_c': (47.0, 40.0, 49.0, '°C'),   # Battery temperature from which the page warns
    'stop_temperature_c': (50.0, 45.0, 52.0, '°C'),   # Battery temperature at which the device shuts down, below the 55 °C of the thermal cut-outs
    'sensor_timeout_min': (10.0, 1.0, 15.0, 'min'),   # Time without a temperature reading until shutdown
    'low_battery_h': (9.0, 1.0, 20.0, 'h'),   # Running time from which the battery counts as low
    'stream_timeout_s': (10.0, 5.0, 30.0, 's'),   # Time without picture or answer until the alarm
    'light_percent': (30.0, 0.0, 100.0, '%'),   # Brightness before anybody has set one
    'login_attempts': (5.0, 3.0, 10.0, ''),   # Wrong passwords until the block
    'login_block_min': (5.0, 1.0, 60.0, 'min'),   # Length of the block
}
