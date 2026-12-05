"""
What the station knows about the robot, built up from the lines it sends.
"""

from shared import names
from shared.protocol import DrivetrainReport, MessageDispatcher, RadarReport, RobotStatus
from shared.radar_reading import RadarReading
from shared.robot_constants import RADAR_PLACEMENTS

SWEEP_LIFETIME_S = 8.0  # a sweep reading fades over this long unless the sweep repaints it
LIVE_S = 1.5  # a sensor's latest reading counts as current for this long
ROBOT_ALIVE_S = 2.5  # the robot sends status every second; this long without one means it's gone
DRIVETRAIN_LIVE_S = 1.5  # the robot sends it at least every second
SWEEP_BUCKET_DEG = 5  # the sweep's step size

type Trace = list[tuple[float, RadarReading]]


class SweepMap:
    """The latest reading at each bearing, the way a sweep repaints a radar
    screen. Readings fade over `lifetime_s` and vanish unless repainted."""

    def __init__(self, lifetime_s: float) -> None:
        self.lifetime_s = lifetime_s
        self._readings: dict[int, tuple[float, RadarReading]] = {}

    def add(self, reading: RadarReading, now: float) -> None:
        self._readings[round(reading.azimuth_deg / SWEEP_BUCKET_DEG)] = (now, reading)

    def clear(self) -> None:
        self._readings.clear()

    def trace(self, now: float) -> Trace:
        """Expired readings dropped."""
        for bucket in [b for b, (received, _) in self._readings.items() if now - received > self.lifetime_s]:
            del self._readings[bucket]
        return [
            (1 - (now - received) / self.lifetime_s, reading)
            for _, (received, reading) in sorted(self._readings.items())
        ]


class Telemetry:
    def __init__(self) -> None:
        self._dispatcher = MessageDispatcher()
        self._dispatcher.register(RadarReport, self._on_radar_report)
        self._dispatcher.register(RobotStatus, self._on_status)
        self._dispatcher.register(DrivetrainReport, self._on_drivetrain)
        self._now = 0.0  # when the lines being handled arrived

        self._sweep = SweepMap(SWEEP_LIFETIME_S)
        self._latest: dict[str, tuple[float, RadarReading]] = {}
        self._status: RobotStatus | None = None
        self._status_at = 0.0
        self._drivetrain: DrivetrainReport | None = None
        self._drivetrain_at = 0.0

    def receive(self, lines: list[str], now: float) -> None:
        self._now = now
        for line in lines:
            self._dispatcher.dispatch(line)

    def status(self, now: float) -> RobotStatus | None:
        """The robot's latest status, or None if it has gone quiet."""
        if self._status is None or now - self._status_at >= ROBOT_ALIVE_S:
            return None
        return self._status

    def drivetrain(self, now: float) -> DrivetrainReport | None:
        """What the robot's motors are doing, or None if it hasn't said lately."""
        if self._drivetrain is None or now - self._drivetrain_at >= DRIVETRAIN_LIVE_S:
            return None
        return self._drivetrain

    def turret_sweeping(self) -> bool:
        """Anything but manual aiming sweeps: scan, or a routine like the alarm."""
        return self._status is not None and self._status.turret not in (names.MANUAL_AIM_RADAR, names.IDLE)

    def live(self, now: float) -> dict[str, RadarReading | None]:
        """Each radar's current reading, or None if it hasn't sent one lately."""
        live: dict[str, RadarReading | None] = {}
        for name in RADAR_PLACEMENTS:
            received, reading = self._latest.get(name, (None, None))
            live[name] = reading if received is not None and now - received < LIVE_S else None
        return live

    def sweeps(self, now: float) -> dict[str, Trace]:
        """Radar name -> its sweep trace, for the radars that are sweeping."""
        return {names.TURRET_RADAR: self._sweep.trace(now)} if self.turret_sweeping() else {}

    def _on_radar_report(self, report: RadarReport) -> None:
        reading = report.reading
        self._latest[reading.sensor] = (self._now, reading)
        if reading.sensor == names.TURRET_RADAR and self.turret_sweeping():
            self._sweep.add(reading, self._now)

    def _on_status(self, status: RobotStatus) -> None:
        if self._status is None or status.turret != self._status.turret:
            self._sweep.clear()  # a new sweep starts clean, and leaving sweep mode leaves nothing behind
        self._status = status
        self._status_at = self._now

    def _on_drivetrain(self, report: DrivetrainReport) -> None:
        self._drivetrain = report
        self._drivetrain_at = self._now
