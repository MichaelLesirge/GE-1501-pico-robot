"""
Differential-drive kinematics
"""


class RobotVelocities:
    """How the whole robot moves: forward speed and turn rate."""

    def __init__(self, vx: float = 0.0, omega: float = 0.0) -> None:
        self.vx = vx
        self.omega = omega

    def plus(self, other: "RobotVelocities") -> "RobotVelocities":
        return RobotVelocities(self.vx + other.vx, self.omega + other.omega)

    def times(self, factor: float) -> "RobotVelocities":
        return RobotVelocities(self.vx * factor, self.omega * factor)

    def __repr__(self) -> str:
        return "RobotVelocities(vx={:.2f}, omega={:.3f})".format(self.vx, self.omega)


class DifferentialDriveWheelSpeeds:
    """Speed of each side of the drivetrain."""

    def __init__(self, left: float = 0.0, right: float = 0.0) -> None:
        self.left = left
        self.right = right

    def plus(self, other: "DifferentialDriveWheelSpeeds") -> "DifferentialDriveWheelSpeeds":
        return DifferentialDriveWheelSpeeds(self.left + other.left, self.right + other.right)

    def times(self, factor: float) -> "DifferentialDriveWheelSpeeds":
        return DifferentialDriveWheelSpeeds(self.left * factor, self.right * factor)

    def desaturate(self, max_speed: float) -> "DifferentialDriveWheelSpeeds":
        """Scale both wheels down together so neither exceeds max_speed."""
        fastest = max(abs(self.left), abs(self.right))
        if fastest <= max_speed:
            return self
        return self.times(max_speed / fastest)

    def __repr__(self) -> str:
        return "DifferentialDriveWheelSpeeds(left={:.2f}, right={:.2f})".format(self.left, self.right)


class DifferentialDriveKinematics:
    """Converts between robot velocities and wheel speeds."""

    def __init__(self, track_width: float) -> None:
        if track_width <= 0:
            raise ValueError("track_width must be positive")
        self.track_width = track_width

    def to_wheel_speeds(self, velocities: RobotVelocities) -> DifferentialDriveWheelSpeeds:
        turn = velocities.omega * self.track_width / 2
        return DifferentialDriveWheelSpeeds(velocities.vx - turn, velocities.vx + turn)

    def to_robot_velocities(self, wheels: DifferentialDriveWheelSpeeds) -> RobotVelocities:
        return RobotVelocities(
            (wheels.left + wheels.right) / 2,
            (wheels.right - wheels.left) / self.track_width,
        )
