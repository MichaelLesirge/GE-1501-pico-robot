"""Range finder on a mount. The mount can be fixed or a servo."""

from hardware.servo import Servo
from hardware.ultrasonic import Ultrasonic
from shared.radar_reading import RadarReading
from util.math_util import median
from util.timer import Timer

SERVO_SETTLE_MS = 50
DEFAULT_SAMPLES = 1
PING_GAP_MS = 30
PING_STALE_MS = 3 * PING_GAP_MS


class Mount:
    """Points a sensor."""

    def set_degrees(self, degrees: float) -> None:
        raise NotImplementedError

    def get_degrees(self) -> float:
        raise NotImplementedError

    def is_settled(self) -> bool:
        """True once the mount points where it was last sent."""
        raise NotImplementedError


class FixedMount(Mount):
    """A sensor that always faces one way.."""

    def __init__(self, degrees: float) -> None:
        self._degrees = degrees

    def set_degrees(self, degrees: float) -> None:
        # self._degrees = degrees
        pass  # ignore attempts to move it

    def get_degrees(self) -> float:
        return self._degrees

    def is_settled(self) -> bool:
        return True


class ServoMount(Mount):
    """A sensor on a servo. It counts as settled once the servo has had time to get there."""

    def __init__(self, servo: Servo, settle_ms: int = SERVO_SETTLE_MS) -> None:
        self.servo = servo
        self.settle_ms = settle_ms
        self._target_degrees: float | None = None
        self._moving = Timer()

    def set_degrees(self, degrees: float) -> None:
        self.servo.set_degrees(degrees)
        if degrees == self._target_degrees:
            return
        self._target_degrees = degrees
        self._moving.restart()

    def get_degrees(self) -> float:
        return self.servo.get_degrees()

    def is_settled(self) -> bool:
        return not self._moving.is_running() or self._moving.has_elapsed(self.settle_ms)


class Radar:
    """A range finder on a mount. `name` says which radar its readings came from (shared.names)."""

    def __init__(self, name: str, range_finder: Ultrasonic, mount: Mount) -> None:
        self.name = name
        self.range_finder = range_finder
        self.mount = mount
        self._latest: RadarReading | None = None
        self._aim_deg: float | None = None
        self._samples: list[float] = []  # pings so far towards the next sample() reading
        self._since_ping = Timer()

    def set_degrees(self, degrees: float) -> None:
        if degrees != self._aim_deg:
            self._aim_deg = degrees
            self.discard_samples()  # they were taken pointing somewhere else
        self.mount.set_degrees(degrees)

    def is_settled(self) -> bool:
        """True once the radar points where it was last sent, so a reading means something."""
        return self.mount.is_settled()

    def measure(self, samples: int = DEFAULT_SAMPLES) -> RadarReading:
        """Measure in the direction the radar points now. Blocks while the sensor works."""
        distances = [self.range_finder.measure_distance_cm() for _ in range(samples)]
        self._latest = RadarReading(self.name, self.mount.get_degrees(), median(distances))
        return self._latest

    def sample(self, samples: int = DEFAULT_SAMPLES) -> RadarReading | None:
        if self._since_ping.has_elapsed(PING_STALE_MS):
            self.discard_samples()
        if not self._since_ping.restart_if_elapsed(PING_GAP_MS):
            return None
        self._samples.append(self.range_finder.measure_distance_cm())
        if len(self._samples) < samples:
            return None
        self._latest = RadarReading(self.name, self.mount.get_degrees(), median(self._samples))
        self._samples = []
        return self._latest

    def discard_samples(self) -> None:
        """Start the next sample() reading from scratch."""
        self._samples = []

    def get_latest(self) -> RadarReading | None:
        """The last reading taken, by whichever command is running the radar."""
        return self._latest
