"""Pure logic for the signal meter: no Bluetooth, no clock, no files."""

from statistics import median

# Advertisements arrive seconds apart, so a shorter window is often empty.
WINDOW_S = 8


def smooth(readings, now_s):
    """Median of the recent (time_s, rssi) readings, or None if there are none."""
    # RSSI of 0 or more (CoreBluetooth uses 127) means "not available".
    recent = [rssi for t, rssi in readings if now_s - t <= WINDOW_S and rssi < 0]
    return median(recent) if recent else None


def strength(rssi):
    """-100 dBm or weaker is 0, -40 dBm or stronger is 100."""
    return round(min(100, max(0, (rssi + 100) / 60 * 100)))


def beep_interval_s(rssi):
    return 1.5 - 1.35 * strength(rssi) / 100


def strongest_first(devices):
    """{address: (name, rssi)} to [(address, name, rssi)]."""
    return sorted(((a, n, r) for a, (n, r) in devices.items()), key=lambda d: -d[2])


def clean_name(name):
    # Names come from any radio nearby and could carry terminal escape codes.
    return "".join(c for c in name or "" if c.isprintable()) or "(no name)"


_FONT = [
    "### ..# ### ### #.# ### ### ### ### ###",
    "#.# ..# ..# ..# #.# #.. #.. ..# #.# #.#",
    "#.# ..# ### ### ### ### ### ..# ### ###",
    "#.# ..# #.. ..# ..# ..# #.# ..# #.# ..#",
    "### ..# ### ### ..# ### ### ..# ### ###",
]


def big(number):
    rows = []
    for line in _FONT:
        glyphs = line.split()
        row = "  ".join(glyphs[int(d)] for d in str(number))
        rows.append(row.replace("#", "██").replace(".", "  "))
    return "\n".join(rows)
