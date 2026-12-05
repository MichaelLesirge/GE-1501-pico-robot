from framework.commands import Command
from hardware.led_strip import LedStrip
from shared import names
from station_link import StationLink
from subsystems.radar import Radar
from util.color import OFF, dim, mix
from util.timer import Timer

FRAME_MS = 30


class LedPattern(Command):
    def __init__(self, name: str, leds: LedStrip) -> None:
        super().__init__(name, leds)
        self.leds = leds
        self._running = Timer()
        self._frame = Timer()
        self._last_frame_ms = 0

    def setup(self) -> None:
        self._running.restart()
        self._frame.stop()
        self._last_frame_ms = 0
        self.reset()

    def execute(self) -> None:
        if not self._frame.restart_if_elapsed(FRAME_MS):
            return
        elapsed_ms = self._running.elapsed_ms()
        self.draw(elapsed_ms, elapsed_ms - self._last_frame_ms)
        self._last_frame_ms = elapsed_ms
        self.leds.write()

    def teardown(self) -> None:
        self.leds.clear()

    def reset(self) -> None:
        """Called each time the pattern starts."""

    def draw(self, elapsed_ms: int, step_ms: int) -> None:
        """Set every LED for this frame"""
        raise NotImplementedError


class ConnectionLeds(LedPattern):
    WAITING_STEP_MS = 120  # how long the dot stays on each LED
    FLASH_MS = 1000  # how long to flash after connecting
    FLASH_STEP_MS = 125  # on/off for this long

    CONNECTED_COLOR = (0, 60, 0)
    WAITING_COLOR = (0, 0, 25)

    def __init__(self, leds: LedStrip, station: StationLink, connected: LedPattern) -> None:
        super().__init__(names.CONNECTION_LEDS, leds)
        self.station = station
        self.connected = connected
        self._connected_at_ms: int | None = None  # elapsed_ms when the station showed up

    def reset(self) -> None:
        self.connected.reset()
        # Already connected (say, a routine just gave the LEDs back): skip the flash.
        self._connected_at_ms = -self.FLASH_MS if self.station.is_connected() else None

    def draw(self, elapsed_ms: int, step_ms: int) -> None:
        if not self.station.is_connected():
            self._connected_at_ms = None
            self.leds.fill(OFF)
            self.leds[elapsed_ms // self.WAITING_STEP_MS % len(self.leds)] = self.WAITING_COLOR
            return

        if self._connected_at_ms is None:
            self._connected_at_ms = elapsed_ms
            self.connected.reset()

        since_ms = elapsed_ms - self._connected_at_ms
        if since_ms < self.FLASH_MS:
            lit = since_ms // self.FLASH_STEP_MS % 2 == 0
            self.leds.fill(self.CONNECTED_COLOR if lit else OFF)
        else:
            self.connected.draw(since_ms - self.FLASH_MS, step_ms)


class Distance(LedPattern):
    CLOSE_CM = 10.0
    FAR_CM = 100.0

    FAR_COLOR = (20, 0, 40)
    CLOSE_COLOR = (255, 70, 40)

    def __init__(self, name: str, leds: LedStrip, radar: Radar) -> None:
        super().__init__(name, leds)
        self.radar = radar

    def draw(self, elapsed_ms: int, step_ms: int) -> None:
        reading = self.radar.get_latest()
        if reading is None:
            self.leds.fill(OFF)
            return

        closeness = (self.FAR_CM - reading.distance_cm) / (self.FAR_CM - self.CLOSE_CM)
        closeness = max(0.0, min(1.0, closeness))
        color = mix(self.FAR_COLOR, self.CLOSE_COLOR, closeness)

        # The last lit LED glows partway, so the bar's end moves smoothly.
        lit = closeness * len(self.leds)
        for i in range(len(self.leds)):
            self.leds[i] = dim(color, lit - i)


def _triangle(cycles: float) -> float:
    """0 -> 1 -> 0 once per cycle."""
    phase = cycles % 1.0
    return 2 * phase if phase < 0.5 else 2 * (1 - phase)
