"""
Routines: named commands the control station (or the robot's button) can
start and stop. To add one, build it in make_routines(); to trigger it from
the laptop, give it a name in shared/names.py and a key in station/controls.py.
"""

from commands.drive import DriveDistance, DriveFor, TurnAngle
from commands.led_patterns import Distance
from commands.radar import SweepRadar
from framework.commands import Command, Sequence
from hardware.buzzer import Buzzer
from hardware.led_strip import LedStrip
from shared import names
from shared.kinematics import RobotVelocities
from station_link import StationLink
from subsystems.drivetrain import Drivetrain
from subsystems.radar import Radar
from sweep.listeners import ProximityAlarm, StationReporter

BUTTON_COMMAND: str = names.DRIVE_SEQUENCE


def make_named_commands(
    drivetrain: Drivetrain, turret: Radar, front: Radar, station: StationLink, leds: LedStrip, buzzer: Buzzer
) -> dict[str, Command]:
    routines = [
        SweepRadar(names.SCAN, turret, StationReporter(station)),
        SweepRadar(names.SCAN_WITH_ALARM, turret, StationReporter(station), ProximityAlarm(leds, buzzer)),
        square(drivetrain),
        Distance(names.DISTANCE_LEDS, leds, front),
    ]
    return {routine.name: routine for routine in routines}


def square(drivetrain: Drivetrain) -> Command:
    sides = []
    for _ in range(4):
        sides.append(DriveDistance(drivetrain, 30.00))
        sides.append(DriveFor("pause", drivetrain, RobotVelocities(), 1000))
        sides.append(TurnAngle(drivetrain, 90.0))
        sides.append(DriveFor("pause", drivetrain, RobotVelocities(), 1000))
    return Sequence(names.DRIVE_SEQUENCE, *sides)
