import time

from machine import Pin, time_pulse_us

SPEED_OF_SOUND_CM_PER_US = 0.0343
MAX_DISTANCE_CM = 400.0  # the HC-SR04's rated range??


class Ultrasonic:
    """An HC-SR04 style range finder."""

    def __init__(self, trigger_pin: int, echo_pin: int) -> None:
        self._trigger = Pin(trigger_pin, Pin.OUT)
        self._echo = Pin(echo_pin, Pin.IN)

    def measure_distance_cm(self, max_distance_cm: float = MAX_DISTANCE_CM) -> float:
        self._trigger.low()
        time.sleep_us(2)
        self._trigger.high()
        time.sleep_us(10)
        self._trigger.low()

        timeout_us = int(max_distance_cm * 2 / SPEED_OF_SOUND_CM_PER_US)
        pulse_us = time_pulse_us(self._echo, 1, timeout_us)
        if pulse_us < 0:  # no echo
            return max_distance_cm
        return pulse_us / 2 * SPEED_OF_SOUND_CM_PER_US
