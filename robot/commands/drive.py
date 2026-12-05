import math

from framework.commands import Command
from shared import names
from shared.kinematics import RobotVelocities
from shared.robot_constants import MAX_TURN_RATE_RAD_S, MAX_WHEEL_SPEED_CM_S
from subsystems.drivetrain import Drivetrain
from util.timer import Timeout, Timer

DRIVE_TIMEOUT_MS = 500

DEFAULT_SPEED_CM_S = 0.5 * MAX_WHEEL_SPEED_CM_S
DEFAULT_TURN_RATE_DEG_S = 90.0

STOPPED = RobotVelocities()


def _duration_ms(amount: float, rate_per_s: float) -> int:
    return int(abs(amount) / rate_per_s * 1000) if rate_per_s > 0 else 0


DRIVE_DISTANCE_TABLE_CM_MS = ()
TURN_ANGLE_TABLE_DEG_MS = (
    (0.0, 0),
    (90.0, _duration_ms(90.0, DEFAULT_TURN_RATE_DEG_S) * 0.75),
    (360.0, _duration_ms(360.0, DEFAULT_TURN_RATE_DEG_S)),
)

"""TODO: None of this really actually works, I think battery voltage and bad construction makes this almost impossible"""


class TeleopDrive(Command):
    """Drive with whatever the control station last asked for; stop if it goes quiet."""

    def __init__(self, drivetrain: Drivetrain) -> None:
        super().__init__(names.TELEOP_DRIVE, drivetrain)
        self.drivetrain = drivetrain
        self._request = STOPPED
        self._request_fresh = Timeout(DRIVE_TIMEOUT_MS)

    def set_request(self, velocities: RobotVelocities) -> None:
        """The station's latest drive request. Accepted while not running, too."""
        self._request = velocities
        self._request_fresh.refresh()

    def execute(self) -> None:
        self.drivetrain.drive(self._request if self._request_fresh.is_fresh() else STOPPED)

    def teardown(self) -> None:
        self.drivetrain.stop()


class DriveFor(Command):
    """Drive at fixed velocities for a fixed time, then stop."""

    def __init__(self, name: str, drivetrain: Drivetrain, velocities: RobotVelocities, duration_ms: int) -> None:
        super().__init__(name, drivetrain)
        self.drivetrain = drivetrain
        self.velocities = velocities
        self.duration_ms = duration_ms
        self._timer = Timer()

    def setup(self) -> None:
        self._timer.restart()

    def execute(self) -> None:
        self.drivetrain.drive(self.velocities)

    def is_finished(self) -> bool:
        return self._timer.has_elapsed(self.duration_ms)

    def teardown(self) -> None:
        self.drivetrain.stop()


class DriveDistance(DriveFor):
    """Drive straight `distance_cm` (negative backs up)."""

    def __init__(
        self,
        drivetrain: Drivetrain,
        distance_cm: float,
        speed_cm_s: float = DEFAULT_SPEED_CM_S,
        duration_offset_ms: int = 0,
    ) -> None:
        speed = min(abs(speed_cm_s), MAX_WHEEL_SPEED_CM_S)
        super().__init__(
            "drive",
            drivetrain,
            RobotVelocities(math.copysign(speed, distance_cm), 0.0),
            _interpolated_duration_ms(DRIVE_DISTANCE_TABLE_CM_MS, distance_cm, speed, DEFAULT_SPEED_CM_S)
            + duration_offset_ms,
        )


class TurnAngle(DriveFor):
    """Spin in place by `degrees`: positive turns left (counter-clockwise), negative right."""

    def __init__(
        self,
        drivetrain: Drivetrain,
        degrees: float,
        rate_deg_s: float = DEFAULT_TURN_RATE_DEG_S,
        duration_offset_ms: int = 0,
    ) -> None:
        rate = min(abs(rate_deg_s), math.degrees(MAX_TURN_RATE_RAD_S))
        super().__init__(
            "turn",
            drivetrain,
            RobotVelocities(0.0, math.copysign(math.radians(rate), degrees)),
            _interpolated_duration_ms(TURN_ANGLE_TABLE_DEG_MS, degrees, rate, DEFAULT_TURN_RATE_DEG_S)
            + duration_offset_ms,
        )


def _interpolated_duration_ms(table, amount: float, rate_per_s: float, table_rate_per_s: float) -> int:
    """Linearly interpolate |amount| in `table`; fall back to _duration_ms outside its range or speed."""
    x = abs(amount)
    if len(table) > 1 and rate_per_s == table_rate_per_s and table[0][0] <= x <= table[-1][0]:
        for i in range(1, len(table)):
            x0, y0 = table[i - 1]
            x1, y1 = table[i]
            if x <= x1:
                return int(y0 if x1 == x0 else y0 + (y1 - y0) * (x - x0) / (x1 - x0))
    return _duration_ms(amount, rate_per_s)
