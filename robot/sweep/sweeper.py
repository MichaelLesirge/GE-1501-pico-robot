"""
Sweeping a radar back and forth, and noticing when something moves closer.
"""

from shared.radar_reading import RadarReading
from shared.robot_constants import TURRET_MAX_DEG, TURRET_MIN_DEG
from shared.units import foot_to_cm
from subsystems.radar import Radar

SWEEP_STEP_DEG = 5.0
MAX_RANGE_CM = foot_to_cm(10)  # further than this counts as "nothing there"


class SweepPattern:
    """The angles a sweep visits, back and forth from one end to the other, and where it's up to."""

    def __init__(self, start_deg: float, end_deg: float, step_deg: float) -> None:
        count = int((end_deg - start_deg) / step_deg + 1e-9) + 1
        self.angles = [start_deg + i * step_deg for i in range(count)]
        self.index = 0
        self._direction = 1

    def __len__(self) -> int:
        return len(self.angles)

    def degrees(self) -> float:
        return self.angles[self.index]

    def go_to_center(self) -> None:
        self.index = len(self.angles) // 2

    def advance(self) -> bool:
        """Step to the next angle. True if the sweep turned around, finishing a pass."""
        previous_direction = self._direction
        last = len(self.angles) - 1
        if self.index == 0:
            self._direction = 1
        elif self.index == last:
            self._direction = -1
        self.index = max(0, min(last, self.index + self._direction))
        return self._direction != previous_direction


class SweepHistory:
    """The reading at each angle on this pass, and on the pass before."""

    def __init__(self, size: int) -> None:
        self._size = size
        self._current: list[RadarReading | None] = [None] * size
        self._previous: list[RadarReading | None] = [None] * size

    def record(self, index: int, reading: RadarReading) -> None:
        self._current[index] = reading

    def finish_pass(self) -> None:
        self._previous = self._current
        self._current = [None] * self._size

    def previous_at(self, index: int) -> RadarReading | None:
        """The last pass's reading at this angle, or None."""
        return self._previous[index]

    def previous_near(self, index: int, radius: int) -> list[RadarReading]:
        """The last pass's readings within `radius` steps of this angle, this one included."""
        low = max(0, index - radius)
        high = min(self._size - 1, index + radius)
        return [reading for reading in self._previous[low : high + 1] if reading is not None]


class MovementDetector:
    """Something moved if a reading is clearly closer than anything seen around that angle last pass.

    Looking at the neighbouring angles too means an object that was already
    there, just a step to the side, doesn't count as movement.
    """

    def __init__(
        self,
        relative_tolerance: float = 0.15,
        absolute_tolerance_cm: float = 5.0,
        neighbor_radius: int = 2,
    ) -> None:
        self.relative_tolerance = relative_tolerance
        self.absolute_tolerance_cm = absolute_tolerance_cm
        self.neighbor_radius = neighbor_radius

    def detect(self, history: SweepHistory, index: int, reading: RadarReading) -> bool:
        if reading.distance_cm > MAX_RANGE_CM:
            return False  # nothing in range; not worth comparing
        if history.previous_at(index) is None:
            return False  # nothing to compare against yet
        nearest_cm = min(old.distance_cm for old in history.previous_near(index, self.neighbor_radius))
        tolerance_cm = max(nearest_cm * self.relative_tolerance, self.absolute_tolerance_cm)
        return nearest_cm - reading.distance_cm > tolerance_cm


class SweepSample:
    """One step of a sweep: what the radar measured, and whether something moved closer since last pass."""

    def __init__(self, reading: RadarReading, movement: bool) -> None:
        self.reading = reading
        self.movement = movement


class SweepListener:
    """Wants each step of a sweep. Override what you need."""

    def requirements(self) -> tuple:
        """Hardware this listener drives, so the sweeping command claims it too."""
        return ()

    def on_sample(self, sample: SweepSample) -> None:
        """The radar took a reading."""

    def update(self) -> None:
        """Called every loop while the sweep runs, for anything that plays out over time."""

    def on_stop(self) -> None:
        """The sweep has ended. Leave the hardware tidy."""


class RadarSweeper:
    """Sweeps a radar back and forth, one step per update() once the radar has settled."""

    def __init__(self, radar: Radar) -> None:
        self.radar = radar
        self.pattern = SweepPattern(TURRET_MIN_DEG, TURRET_MAX_DEG, SWEEP_STEP_DEG)
        self.detector = MovementDetector()
        self.history = SweepHistory(len(self.pattern))

    def start(self) -> None:
        """Begin from the middle, forgetting any previous run."""
        self.history = SweepHistory(len(self.pattern))
        self.pattern.go_to_center()
        self.radar.set_degrees(self.pattern.degrees())
        self.radar.discard_samples()

    def update(self) -> SweepSample | None:
        """The next SweepSample, or None while the radar is still moving or measuring."""
        if not self.radar.is_settled():
            return None

        index = self.pattern.index
        reading = self.radar.sample()
        if reading is None:
            return None  # still collecting pings at this angle
        sample = SweepSample(reading, self.detector.detect(self.history, index, reading))
        self.history.record(index, reading)

        if self.pattern.advance():
            self.history.finish_pass()
        self.radar.set_degrees(self.pattern.degrees())
        return sample
