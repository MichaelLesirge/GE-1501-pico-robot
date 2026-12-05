import time

from machine import Pin


class Button:
    """A push button wired from `pin` to ground (uses the internal pull-up)."""

    def __init__(self, pin: int, debounce_ms: int = 50) -> None:
        self.debounce_ms = debounce_ms
        self._pin = Pin(pin, Pin.IN, Pin.PULL_UP)
        self._pressed = False
        self._changed_ms = time.ticks_ms()

    def was_pressed(self) -> bool:
        """True once per press. Call it every loop."""
        now = time.ticks_ms()
        pressed = self._pin.value() == 0
        if pressed == self._pressed or time.ticks_diff(now, self._changed_ms) < self.debounce_ms:
            return False
        self._pressed = pressed
        self._changed_ms = now
        return pressed
