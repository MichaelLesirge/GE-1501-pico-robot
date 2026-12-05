import argparse
import enum
import time

import pygame

from shared import names
from shared.kinematics import DifferentialDriveKinematics, DifferentialDriveWheelSpeeds, RobotVelocities
from shared.names import DISTANCE_LEDS
from shared.protocol import DriveRequest
from shared.robot_constants import MAX_WHEEL_SPEED_CM_S, TRACK_WIDTH_CM
from shared.units import foot_to_cm
from station.controls import DriverControls, XboxAxis, XboxButton
from station.drive_modes import (
    CurvatureDrive,
    KeyboardDrive,
    OneStickArcadeDrive,
    TankDrive,
    TwoStickArcadeDrive,
)
from station.robot_commander import RobotCommander
from station.robot_link import LinkState, RobotLink
from station.telemetry import Telemetry
from station.util.cycle import Cycle
from station.views import BACKGROUND, WARNING, Alert, DriveDisplay, Fonts, Frame, Row, draw_screen

ROBOT_ADDRESS = "FC:45:C3:24:C4:77"

WINDOW_SIZE = (1200, 720)
FPS = 60


class MotorView(enum.Enum):
    STATION = enum.auto()
    REQUESTED = enum.auto()
    APPLIED = enum.auto()


class App:
    def __init__(self, robot_address: str, verbose: bool = False) -> None:

        pygame.init()
        pygame.display.set_caption("Pico Link")
        self.screen = pygame.display.set_mode(WINDOW_SIZE, pygame.RESIZABLE)
        self.clock = pygame.time.Clock()
        self.fonts = Fonts()

        self.controls = DriverControls()
        self.drive_modes = Cycle(
            mode(self.controls) for mode in (TwoStickArcadeDrive, OneStickArcadeDrive, TankDrive, CurvatureDrive)
        )
        self.keyboard_drive = KeyboardDrive(self.controls)

        self.kinematics = DifferentialDriveKinematics(TRACK_WIDTH_CM)
        self.link = RobotLink(robot_address, stop=DriveRequest(RobotVelocities()), verbose=verbose)
        self.robot = RobotCommander(self.link)
        self.telemetry = Telemetry()

        self.wheels = DifferentialDriveWheelSpeeds()
        self.velocities = RobotVelocities()

        self.max_range_cm = foot_to_cm(4)
        self.motor_views = Cycle(MotorView)
        self.joystick_alert = True

        self._configure_bindings()

    # --------- BINDINGS ----------

    def _configure_bindings(self) -> None:
        bind = self.controls.bind

        aim_step_deg = 15
        bind(lambda: self.robot.nudge_aim(+aim_step_deg), key=pygame.K_q, button=XboxButton.LEFT_BUMPER)
        bind(lambda: self.robot.nudge_aim(-aim_step_deg), key=pygame.K_e, button=XboxButton.RIGHT_BUMPER)

        zoom_step_cm = foot_to_cm(1)
        bind(lambda: self._zoom(-zoom_step_cm), key=pygame.K_EQUALS)
        bind(lambda: self._zoom(+zoom_step_cm), key=pygame.K_MINUS)

        bind(self.motor_views.next, key=pygame.K_TAB, button=XboxButton.BACK)
        bind(lambda: self.drive_modes.next().reset(), button=XboxButton.START)

        bind(lambda: self.robot.toggle_routine(names.SCAN), key=pygame.K_SPACE, button=XboxButton.Y)
        bind(lambda: self.robot.toggle_routine(names.SCAN_WITH_ALARM), key=pygame.K_l, button=XboxButton.B)
        bind(lambda: self.robot.toggle_routine(names.DRIVE_SEQUENCE), key=pygame.K_p, button=XboxButton.X)

        for number, pattern in enumerate((DISTANCE_LEDS,), start=1): # TODO, some fun patterns
            bind(lambda pattern=pattern: self.robot.toggle_routine(pattern), key=pygame.K_0 + number)

    # ---------- INPUT ----------

    def _handle_events(self) -> bool:
        for event in pygame.event.get():
            if event.type == pygame.QUIT or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE):
                return False
            self.controls.handle_event(event)
            if event.type == pygame.JOYDEVICEREMOVED and not self.controls.is_joystick_connected():
                self.joystick_alert = True
        return True

    def _zoom(self, change_cm: float) -> None:
        self.max_range_cm = max(foot_to_cm(1), min(foot_to_cm(10), self.max_range_cm + change_cm))

    # ---------- PER FRAME ----------

    def _update(self, now: float) -> None:
        dt_s = self.clock.get_time() / 1000

        powers = self.drive_modes.current().powers(dt_s).plus(self.keyboard_drive.powers(dt_s))

        if powers.left != 0 or powers.right != 0 or self.controls.is_joystick_connected():
            self.joystick_alert = False

        self.wheels = powers.times(MAX_WHEEL_SPEED_CM_S).desaturate(MAX_WHEEL_SPEED_CM_S)
        self.velocities = self.kinematics.to_robot_velocities(self.wheels)
        self.robot.drive(self.velocities)
        self.robot.horn(self.controls.trigger(XboxAxis.RIGHT_TRIGGER))

        self.telemetry.receive(self.link.receive_all(), now)

    def _draw(self, now: float) -> None:
        self.screen.fill(BACKGROUND)
        frame = Frame(
            status_rows=self._status_rows(now),
            drive=self._drive_display(now),
            sweeps=self.telemetry.sweeps(now),
            live=self.telemetry.live(now),
            aim_deg=self.robot.get_aim_deg(),
            max_range_cm=self.max_range_cm,
            alerts=self._alerts(),
        )
        draw_screen(self.screen, self.fonts, frame)
        pygame.display.flip()

    def _drive_display(self, now: float) -> DriveDisplay:
        bars = None
        velocities = None
        report = self.telemetry.drivetrain(now)
        motor_view = self.motor_views.current()
        if motor_view is MotorView.STATION:
            velocities = self.velocities
            bars = self.wheels.times(1.0 / MAX_WHEEL_SPEED_CM_S)
        elif report is not None:
            velocities = self.kinematics.to_robot_velocities(report.requested.times(MAX_WHEEL_SPEED_CM_S))
            bars = report.requested if motor_view is MotorView.REQUESTED else report.applied
        return DriveDisplay(motor_view.name, percentage_bars=bars, velocities=velocities)

    def _status_rows(self, now: float) -> list[Row]:
        link = self.link.get_state()
        robot = self.telemetry.status(now)
        input_mode = self.drive_modes.current() if self.controls.is_joystick_connected() else self.keyboard_drive
        return [
            Row.status("LINK", link.value, ok=link is LinkState.CONNECTED),
            Row.maybe("DRIVE", robot and robot.drive.upper()),
            Row.maybe("TURRET", robot and robot.turret.upper()),
            Row.maybe("LEDS", robot and robot.leds.upper()),
            Row.status("INPUT", input_mode.NAME, ok=True),
        ]

    def _alerts(self) -> list[Alert]:
        alerts = []
        if (error := self.link.get_last_error()) is not None:
            alerts.append(Alert(error, WARNING))
        if self.joystick_alert:
            alerts.append(Alert("Joystick not found", WARNING))

        return alerts

    # --------- RUN ----------

    def run(self) -> None:
        self.link.start()
        try:
            while self._handle_events():
                now = time.monotonic()
                self._update(now)
                self._draw(now)
                self.clock.tick(FPS)
        finally:
            self.link.close()
            pygame.quit()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--address", default=ROBOT_ADDRESS, help="the HM-10's Bluetooth address")
    parser.add_argument("-v", "--verbose", action="store_true", help="print every line sent and received")
    args = parser.parse_args()
    App(args.address, verbose=args.verbose).run()
