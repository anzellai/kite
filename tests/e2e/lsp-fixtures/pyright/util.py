from dataclasses import dataclass


@dataclass
class Point:
    x: int
    y: int


def describe(p: Point) -> str:
    """Returns the point as text."""
    return f"{p.x},{p.y}"
