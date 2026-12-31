"""Pins and settings, written by SpecProduce from the specification. Do not edit: the next build overwrites it."""

TEMP_SDA = 'D4'   # Shared I2C data to inner TMP117 at 0x48; D4/SDA assignment from guidelines-baby-sock-sensor.md [X].
TEMP_SCL = 'D5'   # Shared I2C clock to inner TMP117; D5/SCL assignment from guidelines-baby-sock-sensor.md [X].
AMBIENT_SDA = 'D4'   # Same I2C data bus, outer TMP117 at 0x49; shared bus pins are intentional.
AMBIENT_SCL = 'D5'   # Same I2C clock bus for the outer compensation sensor.

ACTIVE_LOW = []

SETTINGS = {   # name: (value, min, max, unit)
    'sample_interval_s': (10.0, 5.0, 60.0, 's'),   # Pod temperature sampling period; changing it requires runtime recalculation
    'warmup_min': (15.0, 5.0, 30.0, 'min'),   # Contact settling period before comfort decisions
    'contact_step_c': (3.0, 1.0, 6.0, '°C'),   # Abrupt change within 60 s that marks contact uncertain; absolute low temperature is not an off-foot cutoff
    'ble_advertising_interval_s': (2.0, 1.0, 10.0, 's'),   # Pod advertisement/heartbeat period used in the runtime budget; changing it requires current re-measurement
    'ble_tx_power_dbm': (0.0, -20.0, 4.0, 'dBm'),   # Nominal BLE transmit power, unverified for runtime until measured
    'cool_threshold_c': (28.0, 24.0, 32.0, '°C'),   # Persistent cool-foot notice threshold; assumed, not clinically established
    'warm_threshold_c': (36.5, 35.0, 38.0, '°C'),   # Persistent warm-foot check threshold; assumed, not clinically established
    'message_delay_min': (15.0, 5.0, 60.0, 'min'),   # Continuous in-band time before a comfort-check notice
    'stale_after_s': (180.0, 60.0, 600.0, 's'),   # Maximum valid-reading age before no connection; default follows the knowledge base
    'push_enabled': (0.0, 0.0, 1.0, ''),   # 0 disables ntfy push; 1 enables it only with a user-entered topic and no personal name
}
