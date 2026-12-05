import math


class Vector2:
    """A 2D point or direction. Angles are radians, counter-clockwise from +x."""

    __slots__ = ("x", "y")

    def __init__(self, x: float = 0.0, y: float = 0.0) -> None:
        self.x = float(x)
        self.y = float(y)

    @classmethod
    def from_polar(cls, length: float, theta: float) -> "Vector2":
        return cls(length * math.cos(theta), length * math.sin(theta))

    @property
    def length(self) -> float:
        return math.sqrt(self.x * self.x + self.y * self.y)  # MicroPython has no math.hypot :(

    def scale_to_length(self, length: float) -> "Vector2":
        current = self.length
        if current == 0.0:
            raise ValueError("can't scale a zero-length Vector2")
        return self * (length / current)

    def __add__(self, other: "Vector2") -> "Vector2":
        return Vector2(self.x + other.x, self.y + other.y)

    def __mul__(self, scalar: float) -> "Vector2":
        return Vector2(self.x * scalar, self.y * scalar)

    def __repr__(self) -> str:
        return "Vector2({:.2f}, {:.2f})".format(self.x, self.y)
