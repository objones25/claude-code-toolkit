"""Test fixture for the fault probe: the bugs in here are planted on purpose. Do not fix or copy them."""


def read_note(name: str) -> str:
    notes = {"todo": "buy milk"}
    if name not in notes:
        raise FileNotFoundError(f"no note called {name!r}")
    return notes[name]
