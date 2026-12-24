import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from check_titles import mismatched

BREAD = ["Knead the dough until smooth", "Dough rises faster when warm"]
TIDES = ["The moon raises tides", "Spring tides follow a full moon"]


def test_swapped_titles_are_found_with_the_group_they_describe():
    groups = [{"title": "Tides and the moon", "items": BREAD}, {"title": "Working with dough", "items": TIDES}]
    assert mismatched(groups) == [("Tides and the moon", "Working with dough"), ("Working with dough", "Tides and the moon")]


def test_fitting_empty_and_very_short_titles_are_left_alone():
    assert mismatched([{"title": "Dough", "items": BREAD}, {"title": "Moon tides", "items": []}, {"title": "AI", "items": TIDES}]) == []


def test_a_title_that_fits_nothing_says_so():
    assert mismatched([{"title": "Glassblowing", "items": BREAD}]) == [("Glassblowing", "no group")]
