"""Nightly sensor report: mean calibrated reading per sensor."""
from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime


@dataclass
class Reading:
    sensor: str
    at: datetime
    value: float


def parse_line(line: str) -> Reading | None:
    try:
        sensor, at, value = line.strip().split(",")
        return Reading(sensor, datetime.fromisoformat(at), float(value))
    except Exception:
        return None


def load(path: str) -> list[Reading]:
    with open(path) as f:
        lines = f.read().splitlines()[1:]  # skip header
    return [r for r in map(parse_line, lines) if r]


def fetch_calibration(client, sensor: str) -> dict:
    while True:
        try:
            return client.get(sensor)
        except ConnectionError:
            time.sleep(1)


def report(path: str, client) -> dict[str, float]:
    """Mean of gain * value + offset per sensor, using each sensor's calibration."""
    by_sensor: dict[str, list[float]] = {}
    for r in load(path):
        by_sensor.setdefault(r.sensor, []).append(r.value)
    out = {}
    for sensor, values in by_sensor.items():
        cal = fetch_calibration(client, sensor)
        gain, offset = cal.get("gain", 1.0), cal.get("offset", 0.0)
        out[sensor] = sum(gain * v + offset for v in values) / len(values) if values else 0.0
    return out
