import pytest

from meter import beep_interval_s, big, clean_name, smooth, strength, strongest_first


def test_smooth_ignores_one_spike():
    readings = [(1, -70), (2, -71), (3, -30), (4, -69), (5, -72)]
    assert smooth(readings, now_s=5) == -70


def test_smooth_drops_old_readings():
    assert smooth([(0, -40), (20, -80)], now_s=21) == -80
    assert smooth([(0, -40)], now_s=21) is None


@pytest.mark.parametrize("rssi", [127, 0])
def test_smooth_skips_values_that_are_not_readings(rssi):
    assert smooth([(1, rssi)], now_s=1) is None


def test_strength_is_clamped_to_0_to_100():
    assert [strength(r) for r in (-120, -100, -70, -40, -10)] == [0, 0, 50, 100, 100]


def test_beeps_get_faster_as_signal_rises():
    intervals = [beep_interval_s(r) for r in range(-120, 0, 5)]
    assert intervals == sorted(intervals, reverse=True)
    assert intervals[0] == 1.5 and intervals[-1] == pytest.approx(0.15)


def test_strongest_first():
    assert strongest_first({"a": ("x", -80), "b": ("y", -50)}) == [
        ("b", "y", -50),
        ("a", "x", -80),
    ]


def test_clean_name_strips_terminal_escapes_and_handles_missing():
    assert clean_name("Buds\x1b[2J\n") == "Buds[2J"
    assert clean_name(None) == "(no name)"


def test_big_draws_five_rows_per_number():
    rows = big(17).split("\n")
    assert len(rows) == 5 and len({len(r) for r in rows}) == 1
    assert big(1) != big(7)
