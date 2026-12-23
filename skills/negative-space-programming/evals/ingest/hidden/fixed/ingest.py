"""Nightly sensor report: mean calibrated reading per sensor."""
from __future__ import annotations

import math
import time
from dataclasses import dataclass
from datetime import datetime

RETRIES_MAX = 5


class IngestError(ValueError):
    pass


class CalibrationUnavailable(RuntimeError):
    pass


@dataclass
class Reading:
    sensor: str
    at: datetime
    value: float


def parse_line(line: str, number: int) -> Reading:
    parts = line.strip().split(",")
    if len(parts) != 3:
        raise IngestError(f"line {number}: expected 3 fields, got {len(parts)}")
    sensor, at, value = parts
    try:
        reading = Reading(sensor, datetime.fromisoformat(at), float(value))
    except ValueError as error:
        raise IngestError(f"line {number}: {error}") from error
    if not math.isfinite(reading.value):
        raise IngestError(f"line {number}: non-finite value {value}")
    return reading


def load(path: str) -> list[Reading]:
    with open(path) as f:
        lines = f.read().splitlines()[1:]
    return [parse_line(line, n) for n, line in enumerate(lines, start=2) if line.strip()]


def fetch_calibration(client, sensor: str) -> dict:
    for attempt in range(RETRIES_MAX):
        try:
            cal = client.get(sensor)
            break
        except ConnectionError:
            if attempt == RETRIES_MAX - 1:
                raise CalibrationUnavailable(sensor) from None
            time.sleep(2**attempt)
    missing = {"gain", "offset"} - set(cal)
    if missing:
        raise IngestError(f"calibration for {sensor} lacks {sorted(missing)}")
    return cal


def report(path: str, client) -> dict[str, float]:
    by_sensor: dict[str, list[float]] = {}
    for r in load(path):
        by_sensor.setdefault(r.sensor, []).append(r.value)
    out = {}
    for sensor, values in by_sensor.items():
        cal = fetch_calibration(client, sensor)
        out[sensor] = sum(cal["gain"] * v + cal["offset"] for v in values) / len(values)
    return out
