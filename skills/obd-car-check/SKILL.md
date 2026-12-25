---
name: obd-car-check
description: Reads a car through an ELM327-style OBD-II adapter (USB or Bluetooth) without changing anything, explains fault codes in plain English with urgency and likely fixes, and checks repair prices. Use when the user has a check engine light, wants a mechanic's quote sanity-checked, wants to inspect a used car before buying, or mentions OBD, OBD2, fault or trouble codes, or a code scanner.
---

# OBD car check

No part of this has been run on a real car. It comes from the python-OBD source and a fake adapter, so say what looks wrong on real hardware.

## Read only

- **Never send mode 04 (clear codes).** It erases the codes, freeze frame and test results that the diagnosis depends on. Never send mode 08 (controls a component) or any other write or actuator command, even if the user wants the light off.
- Send only modes 01 (live data, monitor status), 02 (freeze frame), 03 (stored codes), 06 (test results), 07 (pending codes), 09 (vehicle info) and 0A (permanent codes).
- python-OBD does not protect you: `obd.commands.CLEAR_DTC` counts as supported and `query()` sends it. Query named commands, and never loop over a whole command table or `supported_commands`.

## Connect

The library is [python-OBD](https://github.com/brendan-w/python-OBD), package `obd` (0.7.3 as of 2026-12-25): `uv run --with obd==0.7.3 python read.py PORT`.

- List ports with `uv run --with pyserial python -m serial.tools.list_ports -v`, before and after plugging in or pairing the adapter. Linux names are `/dev/ttyUSB*` (USB) and `/dev/rfcomm*` (Bluetooth); macOS names are under `/dev/cu.*`.
- Always pass the port. `obd.OBD()` with none opens candidate serial ports and writes to them, which can reach other devices.
- Turn the ignition on. `OBD Connected` means the adapter has power but the car isn't answering; start the engine for live data.

```python
import sys
import obd
from obd.decoders import dtc, raw_string

car = obd.OBD(sys.argv[1], fast=False, timeout=30)  # slow settings suit Bluetooth
if car.status() != obd.OBDStatus.CAR_CONNECTED:
    sys.exit(f"not connected: {car.status()}")

def show(label, command, force=False):
    response = car.query(command, force=force)
    print(label, "NO ANSWER" if response.is_null() else response.value)
    return response.value

status = car.query(obd.commands.STATUS).value
if status is None:
    print("status NO ANSWER")
else:
    print("light", status.MIL, "codes", status.DTC_count, status.ignition_type)
    for name, test in vars(status).items():
        if getattr(test, "available", False):
            print(name, "ready" if test.complete else "NOT READY")
show("stored", obd.commands.GET_DTC)
show("freeze frame code", obd.commands.FREEZE_DTC)
on_can = car.protocol_id() in "6789"
show("pending", obd.OBDCommand("PENDING", "mode 07", b"07", 0, dtc if on_can else raw_string, obd.ECU.ALL), force=True)
show("permanent", obd.OBDCommand("PERMANENT", "mode 0A", b"0A", 0, dtc if on_can else raw_string, obd.ECU.ALL), force=True)
for name in ("DISTANCE_SINCE_DTC_CLEAR", "WARMUPS_SINCE_DTC_CLEAR", "TIME_SINCE_DTC_CLEARED"):
    show(name, obd.commands[name])
car.close()
```

- **On non-CAN cars (protocol ids 1 to 5, mostly older ones) `GET_CURRENT_DTC` misreads pending codes** and can return an empty list while one is set. That is why the script prints the raw reply there: decode it by hand (after `47`, two bytes per code, `0000` is padding).
- `NO ANSWER` is not "no codes".
- Live data is `obd.commands.RPM`, `COOLANT_TEMP`, `SHORT_FUEL_TRIM_1`, `LONG_FUEL_TRIM_1` and so on; freeze-frame values have a `DTC_` prefix (`obd.commands.DTC_RPM`). Read the ones that bear on the code, several times.

## Judge what it says

- **A code names a symptom or circuit, not a failed part.** Rank causes from cheapest to most expensive, each with the check that would rule it in or out, before anyone buys a part. Look up manufacturer-specific codes, which the library leaves without a description, for that make, model and year.
- Give each problem an urgency: stop driving, fix soon, or can wait. Ask whether the light blinks: it [blinks during a misfire that is about to damage the catalytic converter](https://www.govinfo.gov/content/pkg/CFR-2014-title40-vol19/pdf/CFR-2014-title40-vol19-sec86-1806-05.pdf), which the codes alone don't show.
- These are emissions codes. An ABS or airbag light can be on while this shows nothing; say it was not checked.
- **Prices come from a source opened now**, never from memory. Give the link, date, area and whether it covers parts, labor or both. With no source, give no figure. Compare a quote line by line, including whether it names the test that proved the part bad. Search by make, model, year and code, never by VIN.

## Used car

- No codes with several monitors `NOT READY`, or little distance or few warm-ups since clearing, suggests the codes were cleared recently. It is a signal, not proof: [disconnecting the battery also resets the monitors](https://www.bar.ca.gov/obd-test-reference), for instance during a battery change. Ask the seller, and suggest reading again after some days of driving.
- Permanent codes [survive both clearing and a battery disconnect](https://www.bar.ca.gov/obd-test-reference), so one next to an empty stored list is strong evidence of a recent fault. Older cars may not answer mode 0A.
- A clean read says nothing about the brakes, body, frame or other things with no emissions sensor. Recommend a mechanic's inspection before buying.
