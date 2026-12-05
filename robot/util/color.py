OFF = (0, 0, 0)

def dim(color: tuple, brightness: float) -> tuple:
    """`color` at `brightness` (0..1) of itself."""
    brightness = max(0.0, min(1.0, brightness))
    return (int(color[0] * brightness), int(color[1] * brightness), int(color[2] * brightness))


def mix(a: tuple, b: tuple, t: float) -> tuple:
    """`a` at t=0, `b` at t=1, blended between."""
    t = max(0.0, min(1.0, t))
    return (int(a[0] + (b[0] - a[0]) * t), int(a[1] + (b[1] - a[1]) * t), int(a[2] + (b[2] - a[2]) * t))


def hue(h: float, level: int = 60) -> tuple:
    """A fully saturated colour round the colour wheel: 0 red, 1/3 green, 2/3 blue, 1 red again."""
    h = (h % 1.0) * 6
    sector = min(int(h), 5)  # h can round up to 6.0
    rising = h - sector  # 0..1 through this sixth of the wheel
    up, down = int(level * rising), int(level * (1 - rising))
    return (
        (level, up, 0),
        (down, level, 0),
        (0, level, up),
        (0, down, level),
        (up, 0, level),
        (level, 0, down),
    )[sector]
