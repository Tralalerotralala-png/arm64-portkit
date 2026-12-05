from __future__ import annotations


STANDARD_BUTTONS = {0: "south", 1: "east", 2: "west", 3: "north", 4: "left_shoulder", 5: "right_shoulder", 8: "start", 9: "select"}


def map_button(code: int) -> str | None:
    return STANDARD_BUTTONS.get(code)


def map_axis(axis: str, value: float, deadzone: float = 0.15) -> float:
    return 0.0 if abs(value) < deadzone else max(-1.0, min(1.0, value))

