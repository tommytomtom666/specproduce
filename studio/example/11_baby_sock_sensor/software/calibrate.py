"""Computes calibration.json from the A-38 measurements (see README). Runs on any computer with Python.

    python3 calibrate.py measurements.csv calibration.json

Columns: target_c,room_c,fabric_mm,contact,inner_c,outer_c,reference_c
"""
import csv
import json
import sys

TARGETS, ROOMS, FABRICS, CONTACTS = (25, 32, 37), (16, 20, 25), (0.5, 1.2), ("min", "max")
MAX_ERROR_C = 0.3


def fit(rows):
    """Straight line reference - inner = gain * (inner - outer) + offset by least squares."""
    needed = {(t, r, f, c) for t in TARGETS for r in ROOMS for f in FABRICS for c in CONTACTS}
    seen = {(float(row["target_c"]), float(row["room_c"]), float(row["fabric_mm"]), row["contact"].strip())
            for row in rows}
    if needed - seen:
        raise ValueError("{} of {} combinations are missing".format(len(needed - seen), len(needed)))
    points = [(float(r["inner_c"]), float(r["outer_c"]), float(r["reference_c"])) for r in rows]
    x = [inner - outer for inner, outer, _ in points]
    y = [reference - inner for inner, _, reference in points]
    mean_x, mean_y = sum(x) / len(x), sum(y) / len(y)
    spread = sum((a - mean_x) ** 2 for a in x)
    if not spread > 0:
        raise ValueError("inner and outer sensor always differ by the same amount")
    gain = sum((a - mean_x) * (b - mean_y) for a, b in zip(x, y)) / spread
    offset = mean_y - gain * mean_x
    worst = max(abs(gain * a + offset - b) for a, b in zip(x, y))
    return {"validated": worst <= MAX_ERROR_C and 0 <= gain <= 1 and abs(offset) <= 2,
            "gain": round(gain, 5), "offset_c": round(offset, 4), "max_error_c": round(worst, 3)}


def main(arguments):
    with open(arguments[0], newline="") as file:
        result = fit(list(csv.DictReader(file)))
    print(result)
    if not result["validated"]:
        print("NOT VALID: no file written. The pod keeps reporting a sensor fault.")
        return 1
    with open(arguments[1], "w") as file:
        json.dump(result, file)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
