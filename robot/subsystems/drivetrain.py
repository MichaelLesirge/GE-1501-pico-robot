"""A drivetrain with two motors, one for each side of the robot. Open loop control only."""

import time

from machine import PWM, Pin

import robot_map
from shared.kinematics import DifferentialDriveKinematics, DifferentialDriveWheelSpeeds, RobotVelocities
from shared.robot_constants import MAX_WHEEL_SPEED_CM_S, TRACK_WIDTH_CM
from util.math_util import clamp

# tunable parameters
LEFT_KS = 0.25
RIGHT_KS = 0.25
LEFT_SCALE = 0.9
RIGHT_SCALE = 1.0
LEFT_KICKSTART = True
RIGHT_KICKSTART = True

PWM_FREQ_HZ = 1000
STOP_BELOW = 0.00001


class Motor:
    """One side of the drivetrain. Requested and applied powers are -1..1, positive
    for forward; `inverted` flips the wiring, not what these numbers mean."""

    def __init__(
        self,
        forward_pin: int,
        reverse_pin: int,
        pwm_pin: int,
        ks: float,
        scale: float = 1.0,
        inverted: bool = False,
        kickstart: bool = False,
    ) -> None:
        if not 0 <= ks < 1:
            raise ValueError("ks must be in [0, 1)")
        if not 0 < scale <= 1:
            raise ValueError("scale must be in (0, 1]")
        self.ks = ks
        self.scale = scale
        self.inverted = inverted
        self.kickstart = kickstart
        self._forward = Pin(forward_pin, Pin.OUT)
        self._reverse = Pin(reverse_pin, Pin.OUT)
        self._pwm = PWM(Pin(pwm_pin), freq=PWM_FREQ_HZ)
        self._requested = 0.0
        self._applied = 0.0
        self._written: float | None = None  # what the H-bridge was last given

    def set_power(self, power: float) -> None:
        """-1..1 of top speed; anything outside is clamped."""
        if self.kickstart and abs(power) > STOP_BELOW and abs(self._applied) < STOP_BELOW:
            # kickstart: if the motor is stopped and we want to move, jump to full power for a moment
            power = 1.0 if power > 0 else -1.0
        self._requested = clamp(power, -1.0, 1.0)
        self._applied = self._applied_for(self._requested)
        wired = -self._applied if self.inverted else self._applied
        if wired == self._written:
            return
        self._written = wired
        self._forward.value(1 if wired > 0 else 0)
        self._reverse.value(1 if wired < 0 else 0)
        self._pwm.duty_u16(int(abs(wired) * 65535))

    def get_requested_power(self) -> float:
        """The last power asked for, before ks and scale."""
        return self._requested

    def get_applied_power(self) -> float:
        """The duty cycle the motor is actually running at, after ks and scale."""
        return self._applied

    def _applied_for(self, requested: float) -> float:
        magnitude = abs(requested)
        if magnitude < STOP_BELOW:
            return 0.0
        applied = min(1.0, self.ks + (1 - self.ks) * self.scale * magnitude)
        return applied if requested > 0 else -applied


class Drivetrain:
    """Both sides of the robot. NOTE: Open loop only."""

    def __init__(self) -> None:
        self.left = Motor(
            robot_map.LEFT_FORWARD_PIN,
            robot_map.LEFT_REVERSE_PIN,
            robot_map.LEFT_PWM_PIN,
            LEFT_KS,
            LEFT_SCALE,
            kickstart=LEFT_KICKSTART,
        )
        self.right = Motor(
            robot_map.RIGHT_FORWARD_PIN,
            robot_map.RIGHT_REVERSE_PIN,
            robot_map.RIGHT_PWM_PIN,
            RIGHT_KS,
            RIGHT_SCALE,
            inverted=robot_map.RIGHT_INVERTED,
            kickstart=RIGHT_KICKSTART,
        )
        self.kinematics = DifferentialDriveKinematics(TRACK_WIDTH_CM)
        self.stop()

    def drive(self, velocities: RobotVelocities) -> None:
        """Move at `velocities`, slowing both wheels together if either would top out."""
        wheels = self.kinematics.to_wheel_speeds(velocities).desaturate(MAX_WHEEL_SPEED_CM_S)
        self.tank_drive(wheels.left / MAX_WHEEL_SPEED_CM_S, wheels.right / MAX_WHEEL_SPEED_CM_S)

    def tank_drive(self, left_power: float, right_power: float) -> None:
        """Power for each side, -1..1 of top speed."""
        self.left.set_power(left_power)
        self.right.set_power(right_power)

    def stop(self) -> None:
        self.tank_drive(0.0, 0.0)

    def get_requested_powers(self) -> DifferentialDriveWheelSpeeds:
        """Each side's requested power, -1..1, before ks and scale."""
        return DifferentialDriveWheelSpeeds(self.left.get_requested_power(), self.right.get_requested_power())

    def get_applied_powers(self) -> DifferentialDriveWheelSpeeds:
        """Each side's applied power (duty cycle), -1..1, after ks and scale."""
        return DifferentialDriveWheelSpeeds(self.left.get_applied_power(), self.right.get_applied_power())


if __name__ == "__main__":
    drivetrain = Drivetrain()
    drivetrain.tank_drive(0.5, 0.5)
    time.sleep(2)
    drivetrain.stop()
