"""
Things a sweep can do with its samples. Combine them freely in a SweepRadar.
"""

from hardware.buzzer import Buzzer
from hardware.led_strip import LedStrip
from shared.protocol import RadarReport
from station_link import StationLink
from sweep.sweeper import MAX_RANGE_CM, SweepListener, SweepSample
from util.color import OFF
from util.timer import Timer

BAR_COLOR = (0, 0, 25)
ALERT_COLOR = (100, 0, 0)
CHIRP = (True, False, True, False)  # buzzer on/off for each step: two quick beeps
CHIRP_STEP_MS = 50


class StationReporter(SweepListener):
    """Reports every reading to the control station."""

    def __init__(self, station: StationLink) -> None:
        self.station = station

    def on_sample(self, sample: SweepSample) -> None:
        self.station.send(RadarReport(sample.reading))


class ProximityAlarm(SweepListener):
    """A bar on the LEDs that grows out from the middle as things get closer,
    turning red with two quick beeps when something moves closer."""

    def __init__(self, leds: LedStrip, buzzer: Buzzer) -> None:
        self.leds = leds
        self.buzzer = buzzer
        self._chirping = Timer()  # runs while a chirp plays
        self._step = -1

    def requirements(self) -> tuple:
        return (self.leds, self.buzzer)

    def on_sample(self, sample: SweepSample) -> None:
        self._show_distance(sample.reading.distance_cm / MAX_RANGE_CM, sample.movement)
        if sample.movement:
            self._chirping.restart()
            self._step = -1

    def update(self) -> None:
        """Play the chirp a step at a time, so it never blocks the loop."""
        if not self._chirping.is_running():
            return
        step = self._chirping.elapsed_ms() // CHIRP_STEP_MS
        if step >= len(CHIRP):
            self._chirping.stop()
            self.buzzer.off()
        elif step != self._step:
            self._step = step
            self.buzzer.set(CHIRP[step])

    def on_stop(self) -> None:
        self._chirping.stop()
        self.buzzer.off()
        self.leds.clear()

    def _show_distance(self, fraction: float, alert: bool) -> None:
        """A bar that grows out from the back"""
        color = ALERT_COLOR if alert else BAR_COLOR
        for i in range(len(self.leds)):
            self.leds[i] = color if i > fraction * len(self.leds) else OFF
        self.leds.write()
