from machine import PWM, Pin

FREQUENCY_HZ = 50
MIN_DUTY = 1802  # 0 degrees
MAX_DUTY = 7864  # 180 degrees


class Servo:
    """Turns 0..180 degrees."""

    def __init__(self, pin: int) -> None:
        self._pwm = PWM(Pin(pin))
        self._pwm.freq(FREQUENCY_HZ)
        self._degrees = 0.0

    def set_degrees(self, degrees: float) -> None:
        if not 0.0 <= degrees <= 180.0:
            raise ValueError("degrees must be between 0 and 180")
        self._pwm.duty_u16(int(MIN_DUTY + (MAX_DUTY - MIN_DUTY) * degrees / 180.0))
        self._degrees = degrees

    def get_degrees(self) -> float:
        """Where it was last sent. There's no feedback, so it may still be on its way."""
        return self._degrees
