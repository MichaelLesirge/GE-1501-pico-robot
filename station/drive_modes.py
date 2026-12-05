import math
from abc import ABC, abstractmethod

import pygame

from shared.kinematics import DifferentialDriveWheelSpeeds
from station.controls import DriverControls, XboxAxis
from station.util import joystick

STICK_DEADBAND = 0.15
STICK_EXPONENT = 2.0


def arcade(forward: float, turn: float) -> DifferentialDriveWheelSpeeds:
    """Forward and turn (each -1..1) as side powers."""
    return DifferentialDriveWheelSpeeds(forward - turn, forward + turn)


class DriveMode(ABC):
    NAME: str  # shown on the status panel

    def __init__(self, controls: DriverControls) -> None:
        self.controls = controls

    @abstractmethod
    def powers(self, dt_s: float) -> DifferentialDriveWheelSpeeds:
        """This frame's side powers: `dt_s` is seconds since the last frame."""

    def reset(self) -> None:  # noqa: B027 -- optional: only modes that keep state override it
        """Forget anything carried over from earlier frames. Called when the driver switches to this mode."""

    def _stick(self, axis: XboxAxis) -> float:
        """An axis with the deadband and curve applied, flipped so up and left are positive."""
        return joystick.process(
            self.controls.axis(axis), deadband_threshold=STICK_DEADBAND, exponent=STICK_EXPONENT, inverted=True
        )

    def _keys(self, positive: int, negative: int) -> float:
        return joystick.from_buttons(
            self.controls.is_pressed(key=positive), self.controls.is_pressed(key=negative)
        )


class TwoStickArcadeDrive(DriveMode):
    NAME = "TWO_STICK_ARCADE"

    def powers(self, dt_s: float) -> DifferentialDriveWheelSpeeds:
        return arcade(self._stick(XboxAxis.LEFT_Y), self._stick(XboxAxis.RIGHT_X))


class OneStickArcadeDrive(DriveMode):
    NAME = "ONE_STICK_ARCADE"

    def powers(self, dt_s: float) -> DifferentialDriveWheelSpeeds:
        return arcade(self._stick(XboxAxis.LEFT_Y), self._stick(XboxAxis.LEFT_X))


class TankDrive(DriveMode):
    NAME = "TANK"

    def powers(self, dt_s: float) -> DifferentialDriveWheelSpeeds:
        return DifferentialDriveWheelSpeeds(self._stick(XboxAxis.LEFT_Y), self._stick(XboxAxis.RIGHT_Y))


class KeyboardDrive(DriveMode):
    """W/S forward and back, A/D turn."""

    NAME = "KEYS"

    def powers(self, dt_s: float) -> DifferentialDriveWheelSpeeds:
        return arcade(self._keys(pygame.K_w, pygame.K_s), self._keys(pygame.K_a, pygame.K_d))


class CurvatureDrive(DriveMode):
    """254's "cheesy drive": the turn stick sets how sharply to curve, not how fast to spin."""

    NAME = "CURVATURE"

    QUICK_TURN_BELOW = 0.05  # throttle under this (with turn input) turns in place
    TURN_NONLINEARITY = 0.5  # 0..1: how strongly the sine curves bend the turn
    SENSITIVITY = 0.9  # how sharply full turn curves at full throttle
    NEG_INERTIA_SCALAR = 2.0  # light robot, little inertia to fight
    QUICK_STOP_WEIGHT = 0.1  # how quickly quick-stop tracks the spin (0..1 per update)
    QUICK_STOP_SCALAR = 1.0  # 254 uses 2; that jolts a robot this light
    THROTTLE_SLEW_PER_S = 4.0  # 0 to full in 0.25 s; stopping is twice this

    def __init__(self, controls: DriverControls) -> None:
        super().__init__(controls)
        self.reset()

    def reset(self) -> None:
        self._throttle = 0.0  # what was actually sent, so the slew really ramps
        self._previous_turn = 0.0
        self._neg_inertia = 0.0
        self._quick_stop = 0.0

    def powers(self, dt_s: float) -> DifferentialDriveWheelSpeeds:
        throttle = self._stick(XboxAxis.LEFT_Y)
        turn = self._stick(XboxAxis.RIGHT_X)

        curved_turn = self._bend(turn)
        if abs(throttle) < self.QUICK_TURN_BELOW and turn != 0:
            powers = self._turn_in_place(curved_turn)
        else:
            powers = self._curve(self._slew(throttle, dt_s), turn, curved_turn)
        self._previous_turn = turn
        return powers

    def _turn_in_place(self, turn: float) -> DifferentialDriveWheelSpeeds:
        self._throttle = 0.0
        self._quick_stop += (joystick.clamp(turn) * self.QUICK_STOP_SCALAR - self._quick_stop) * (
            self.QUICK_STOP_WEIGHT
        )
        spin = turn * abs(turn)  # squared again: even finer control spinning slowly
        return arcade(0.0, spin)

    def _curve(self, throttle: float, raw_turn: float, turn: float) -> DifferentialDriveWheelSpeeds:
        self._neg_inertia += (raw_turn - self._previous_turn) * self.NEG_INERTIA_SCALAR
        angular = abs(throttle) * (turn + self._neg_inertia) * self.SENSITIVITY - self._quick_stop
        self._neg_inertia = _wind_down(self._neg_inertia)
        self._quick_stop = _wind_down(self._quick_stop)
        return arcade(throttle, angular)

    def _slew(self, target: float, dt_s: float) -> float:
        """Move the throttle towards `target`, faster when heading back towards stopped."""
        rate = self.THROTTLE_SLEW_PER_S
        if abs(target) < abs(self._throttle):
            rate *= 2
        self._throttle = joystick.step_toward(self._throttle, target, rate * dt_s)
        return self._throttle

    def _bend(self, turn: float) -> float:
        """254's turn curve: a sine, twice. Still -1..1, but it lifts small
        turns a little (0.1 -> 0.12), so the stick is squared before this."""
        quarter = math.pi / 2 * self.TURN_NONLINEARITY
        once = math.sin(quarter * turn) / math.sin(quarter)
        return math.sin(quarter * once) / math.sin(quarter)


def _wind_down(accumulator: float) -> float:
    """Take one off an accumulator's size, or zero it once it's under one."""
    if accumulator > 1:
        return accumulator - 1
    if accumulator < -1:
        return accumulator + 1
    return 0.0
