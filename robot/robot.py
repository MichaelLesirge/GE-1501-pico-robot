"""
The robot's hardware, the commands that run it, and one pass of the main loop.

Pins are in robot_map.py, routines in routines.py, and what each command does
is in commands/.
"""

import robot_map
from commands.drive import TeleopDrive
from commands.horn import Horn
from commands.led_patterns import ConnectionLeds, Distance
from commands.radar import RadarPoll
from framework.commands import CommandScheduler
from hardware.button import Button
from hardware.buzzer import Buzzer
from hardware.hm10 import HM10
from hardware.led_strip import LedStrip
from hardware.servo import Servo
from hardware.ultrasonic import Ultrasonic
from named_commands import BUTTON_COMMAND, make_named_commands
from shared import names
from shared.protocol import (
    AimRequest,
    DriveRequest,
    DrivetrainReport,
    HornRequest,
    RobotStatus,
    ToggleRoutineRequest,
)
from shared.robot_constants import TURRET_CENTER_DEG, TURRET_MAX_DEG, TURRET_MIN_DEG
from station_link import StationLink
from subsystems.drivetrain import Drivetrain
from subsystems.radar import FixedMount, Radar, ServoMount
from util.math_util import clamp
from util.timer import Timer

TURRET_POLL_MS = 150
FRONT_POLL_MS = 200
FRONT_FACING_DEG = 90.0
STATUS_REFRESH_MS = 1000
DRIVETRAIN_REFRESH_MS = 300
DRIVETRAIN_MIN_GAP_MS = 150
REPORT_CHECK_MS = 50


class Robot:
    def __init__(self) -> None:
        # ---- hardware ----
        self.drivetrain = Drivetrain()
        self.turret_radar = Radar(
            names.TURRET_RADAR,
            Ultrasonic(robot_map.TURRET_TRIGGER_PIN, robot_map.TURRET_ECHO_PIN),
            ServoMount(Servo(robot_map.TURRET_SERVO_PIN)),
        )
        self.front_radar = Radar(
            names.FRONT_RADAR,
            Ultrasonic(robot_map.FRONT_TRIGGER_PIN, robot_map.FRONT_ECHO_PIN),
            FixedMount(FRONT_FACING_DEG),
        )
        self.leds = LedStrip(robot_map.LED_PIN, robot_map.LED_COUNT)
        self.buzzer = Buzzer(robot_map.BUZZER_PIN)
        self.button = Button(robot_map.BUTTON_PIN, debounce_ms=100)
        self.station = StationLink(
            HM10(robot_map.BLE_UART_ID, robot_map.BLE_TX_PIN, robot_map.BLE_RX_PIN, robot_map.BLE_BAUDRATE)
        )

        # ---- default commands----
        self.scheduler = CommandScheduler()

        self.teleop_cmd = TeleopDrive(self.drivetrain)
        self.manual_aim_cmd = RadarPoll(names.MANUAL_AIM_RADAR, self.turret_radar, self.station, TURRET_POLL_MS)
        self.manual_aim_cmd.aim_at(TURRET_CENTER_DEG)

        self.scheduler.set_default(self.drivetrain, self.teleop_cmd)
        self.scheduler.set_default(self.turret_radar, self.manual_aim_cmd)
        self.scheduler.set_default(
            self.front_radar, RadarPoll(names.FRONT_RADAR, self.front_radar, self.station, FRONT_POLL_MS)
        )
        self.horn_cmd = Horn(self.buzzer, self.station)
        self.scheduler.set_default(self.buzzer, self.horn_cmd)

        # ---- routines ----
        self.commands = make_named_commands(
            self.drivetrain, self.turret_radar, self.front_radar, self.station, self.leds, self.buzzer
        )
        connected_leds = Distance(names.DISTANCE_LEDS, self.leds, self.front_radar)
        self.scheduler.set_default(self.leds, ConnectionLeds(self.leds, self.station, connected_leds))

        self.station.on(DriveRequest, self._on_drive_request)
        self.station.on(AimRequest, self._on_aim_request)
        self.station.on(HornRequest, self._on_horn_request)
        self.station.on(ToggleRoutineRequest, self._on_toggle_routine_request)
        self._report_check = Timer()

    def update(self) -> None:
        """One pass of the main loop."""
        self.station.poll()
        if self.button.was_pressed():
            self.scheduler.toggle(self.commands[BUTTON_COMMAND])
        self.scheduler.run()
        if self._report_check.restart_if_elapsed(REPORT_CHECK_MS):
            self._send_reports()

    def _send_reports(self) -> None:
        self.station.send_state(
            RobotStatus(
                self._running_on(self.drivetrain), self._running_on(self.turret_radar), self._running_on(self.leds)
            ),
            STATUS_REFRESH_MS,
        )
        self.station.send_state(
            DrivetrainReport(self.drivetrain.get_requested_powers(), self.drivetrain.get_applied_powers()),
            DRIVETRAIN_REFRESH_MS,
            DRIVETRAIN_MIN_GAP_MS,
        )

    def shutdown(self) -> None:
        """End everything and stop moving."""
        self.scheduler.cancel_all()
        self.drivetrain.stop()

    # ---------- station requests ----------
    def _on_drive_request(self, request: DriveRequest) -> None:
        self.teleop_cmd.set_request(request.velocities)

    def _on_aim_request(self, request: AimRequest) -> None:
        self.manual_aim_cmd.aim_at(clamp(request.degrees, TURRET_MIN_DEG, TURRET_MAX_DEG))

    def _on_horn_request(self, request: HornRequest) -> None:
        self.horn_cmd.set_level(request.level)

    def _on_toggle_routine_request(self, request: ToggleRoutineRequest) -> None:
        routine = self.commands.get(request.name)
        if routine is not None:
            self.scheduler.toggle(routine)

    # ---------- internals ----------
    def _running_on(self, resource: object) -> str:
        command = self.scheduler.requiring(resource)
        return command.name if command is not None else names.IDLE
