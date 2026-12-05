from machine import PWM, Pin

FULL_DUTY = 65535
HALF_DUTY = 32768


class Buzzer:
    """An active (two-pin) buzzer: it has its own oscillator, so on() always gives
    its one built-in pitch.
    """

    def __init__(self, pin: int) -> None:
        self._pwm = PWM(Pin(pin))
        self._hz = 0
        self.off()

    def on(self) -> None:
        self._pwm.duty_u16(FULL_DUTY)

    def off(self) -> None:
        self._pwm.duty_u16(0)

    def set(self, on: bool) -> None:
        if on:
            self.on()
        else:
            self.off()

    def tone(self, frequency_hz: int) -> None:
        """This is not really a real tone since buzzers have their own oscillator, but it makes a sound."""
        if frequency_hz != self._hz:  # re-setting freq restarts the PWM cycle, which clicks
            self._pwm.freq(frequency_hz)
            self._hz = frequency_hz
        self._pwm.duty_u16(HALF_DUTY)
