"""Find your own lost Bluetooth LE device by signal strength. Nothing is saved.

uv run --no-project --with bleak==3.1.0 python find.py [--list]
"""

import asyncio
import shutil
import subprocess
import sys
import time
from collections import deque

from bleak import BleakScanner
from bleak.exc import BleakBluetoothNotAvailableError

from meter import beep_interval_s, big, clean_name, smooth, strength, strongest_first

LIST_S = 10
HUNT_S = 5 * 60
# The macOS permission dialog can otherwise block the start forever.
START_TIMEOUT_S = 30
SOUND = "/System/Library/Sounds/Tink.aiff"


async def scan(on_advert, run):
    scanner = BleakScanner(on_advert)
    await asyncio.wait_for(scanner.start(), START_TIMEOUT_S)
    try:
        await run()
    finally:
        await scanner.stop()


async def list_devices():
    seen = {}

    def on_advert(device, advert):
        if advert.rssi < 0:
            seen[device.address] = (
                clean_name(advert.local_name or device.name),
                advert.rssi,
            )

    print(f"Scanning for {LIST_S} s...")
    await scan(on_advert, lambda: asyncio.sleep(LIST_S))
    devices = strongest_first(seen)
    for number, (address, name, rssi) in enumerate(devices, 1):
        print(f"{number:3}  {rssi:4} dBm  {name:30}  {address}")
    if not devices:
        print("No devices seen.")
    return devices


def beep():
    if shutil.which("afplay"):
        subprocess.Popen(["afplay", SOUND])
    else:
        print("\a", end="", flush=True)


async def hunt(address, name):
    readings = deque(maxlen=50)

    def on_advert(device, advert):
        if device.address == address:
            readings.append((time.monotonic(), advert.rssi))

    async def show():
        end_s = time.monotonic() + HUNT_S
        while (now_s := time.monotonic()) < end_s:
            rssi = smooth(readings, now_s)
            print(f"\033[2J\033[H{name}   (Ctrl-C to stop)\n")
            if rssi is None:
                print("no signal: move a few steps and wait")
                await asyncio.sleep(0.5)
                continue
            print(big(strength(rssi)))
            print(
                f"\n0 = far or blocked, 100 = very close   ({rssi:.0f} dBm)", flush=True
            )
            beep()
            await asyncio.sleep(beep_interval_s(rssi))
        print(f"Stopped after {HUNT_S // 60} minutes. Run again to continue.")

    await scan(on_advert, show)


async def main():
    devices = await list_devices()
    if "--list" in sys.argv[1:] or not devices:
        return
    choice = input("Number of YOUR device (Enter to quit): ").strip()
    if not choice:
        return
    if not (choice.isdecimal() and 1 <= int(choice) <= len(devices)):
        sys.exit(f"Not a number from 1 to {len(devices)}: {choice!r}")
    address, name, _ = devices[int(choice) - 1]
    await hunt(address, name)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except BleakBluetoothNotAvailableError as error:
        sys.exit(f"Bluetooth unavailable: {error}")
    except asyncio.TimeoutError:  # noqa: UP041 (its own class on Python 3.10)
        sys.exit(
            "Bluetooth did not start: answer the permission dialog, then run again."
        )
    except KeyboardInterrupt:
        pass
