import math


def clamp(value: float, low: float = -1.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def from_buttons(positive: bool, negative: bool) -> float:
    """Two buttons as an axis: 1, -1, or 0 for neither (or both)."""
    return float(positive) - float(negative)


def step_toward(current: float, target: float, max_step: float) -> float:
    """Move `current` towards `target` by at most `max_step`: a slew rate limit."""
    return current + clamp(target - current, -max_step, max_step)


def deadband(value: float, threshold: float = 0.1) -> float:
    """Zero inside `threshold`, rescaled outside it so the output still starts from 0."""
    if abs(value) < threshold:
        return 0.0
    return math.copysign((abs(value) - threshold) / (1.0 - threshold), value)


def scale(value: float, exponent: float = 2.0) -> float:
    """Raise to `exponent`, keeping the sign: finer control near the middle."""
    return math.copysign(abs(value) ** exponent, value)


def invert(value: float, enabled: bool = True) -> float:
    return -value if enabled else value


def process(value: float, deadband_threshold: float = 0.0, exponent: float = 1.0, inverted: bool = False) -> float:
    """Deadband, then curve, then invert, then clamp."""
    value = deadband(value, deadband_threshold)
    value = scale(value, exponent)
    value = invert(value, inverted)
    return clamp(value)
