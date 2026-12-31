"""The advertisement between pod and station. Runs on both. No name is ever part of it.

A classic BLE advertisement carries 31 bytes: 3 flags + 4 header + the 24 bytes packed here.
Times are pod uptime in tenths of a second, temperatures hundredths of a degree.
"""
import struct

COMPANY = 0xFFFF   # identifier for tests without a registered company, unverified
FORMAT = "<BBHBBHHIHhhhBB"
SIZE = 24
MAGIC = 0x53
VERSION = 1
NO_TEMPERATURE = -32768
NO_AGE = 65535
NO_ERROR = 255

CONTACTS = ("warming_up", "settled", "contact_uncertain")
FAULTS = (None, "communication", "range", "uncalibrated", "usb_unknown")

PLAUSIBLE_LOW_C = 5.0     # assumed: outside this range the sensor is faulty or not in use
PLAUSIBLE_HIGH_C = 45.0


def plausible(value):
    return value is not None and PLAUSIBLE_LOW_C <= value <= PLAUSIBLE_HIGH_C


def crc8(data):
    crc = 0
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = ((crc << 1) ^ 7) & 0xFF if crc & 0x80 else crc << 1
    return crc


def _pack_t(value):
    return NO_TEMPERATURE if value is None else int(round(value * 100))


def _unpack_t(value):
    return None if value == NO_TEMPERATURE else value / 100


def encode(p):
    status = CONTACTS.index(p["contact"]) | (4 if p["charging"] else 0) | FAULTS.index(p["fault"]) << 3
    age = NO_AGE if p["age_ds"] is None else min(p["age_ds"], NO_AGE - 1)
    error = NO_ERROR if p["error_c"] is None else int(round(p["error_c"] * 100))
    body = struct.pack(FORMAT, MAGIC, VERSION, p["pod"], p["boot"], status, p["seq"] & 0xFFFF,
                       p["sample_seq"] & 0xFFFF, p["uptime_ds"], age, _pack_t(p["inner"]),
                       _pack_t(p["outer"]), _pack_t(p["foot"]), error, 0)[:-1]
    return body + bytes([crc8(body)])


def advertisement(payload):
    """The complete advertisement: general discoverable, BLE only, manufacturer data."""
    return (b"\x02\x01\x06" + bytes([len(payload) + 3, 0xFF, COMPANY & 0xFF, COMPANY >> 8]) + payload)


def decode(data):
    """Raises ValueError for everything that is not a complete and consistent packet."""
    if len(data) != SIZE or data[0] != MAGIC or data[1] != VERSION or crc8(data[:-1]) != data[-1]:
        raise ValueError("no packet of this pod")
    (_, _, pod, boot, status, seq, sample_seq, uptime, age, inner, outer, foot, error, _) = \
        struct.unpack(FORMAT, data)
    contact, fault = status & 3, status >> 3
    if contact >= len(CONTACTS) or fault >= len(FAULTS):
        raise ValueError("unknown status")
    p = {"pod": pod, "boot": boot, "seq": seq, "sample_seq": sample_seq, "uptime_ds": uptime,
         "age_ds": None if age == NO_AGE else age, "contact": CONTACTS[contact],
         "charging": bool(status & 4), "fault": FAULTS[fault], "inner": _unpack_t(inner),
         "outer": _unpack_t(outer), "foot": _unpack_t(foot),
         "error_c": None if error == NO_ERROR else error / 100}
    if p["charging"] or p["fault"]:
        if p["foot"] is not None:
            raise ValueError("temperature without measurement")
    elif not (plausible(p["inner"]) and plausible(p["outer"]) and plausible(p["foot"])
              and p["age_ds"] is not None and p["error_c"] is not None):
        raise ValueError("incomplete measurement")
    return p
