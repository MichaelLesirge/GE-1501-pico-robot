from shared.kinematics import RobotVelocities
from shared.protocol import AimRequest, DriveRequest, HornRequest, ToggleRoutineRequest
from shared.robot_constants import TURRET_CENTER_DEG, TURRET_MAX_DEG, TURRET_MIN_DEG
from station.robot_link import RobotLink

DRIVE_RESEND_S = 0.0 # always
AIM_RESEND_S = 1.0
HORN_RESEND_S = 0.25


class RobotCommander:
    def __init__(self, link: RobotLink) -> None:
        self.link = link
        self.aim_deg = TURRET_CENTER_DEG
        self._drive_channel = link.open_channel(initial=DriveRequest(RobotVelocities()), every_s=DRIVE_RESEND_S)
        self._aim_channel = link.open_channel(initial=AimRequest(self.aim_deg), every_s=AIM_RESEND_S)
        self._horn_channel = link.open_channel(initial=HornRequest(0.0), every_s=HORN_RESEND_S)

    def drive(self, velocities: RobotVelocities) -> None:
        """Drive at these velocities until told otherwise. Call every frame."""
        self._drive_channel.set(DriveRequest(velocities))

    def aim(self, degrees: float) -> None:
        """Point the turret, clamped to its range."""
        self.aim_deg = max(TURRET_MIN_DEG, min(TURRET_MAX_DEG, degrees))
        self._aim_channel.set(AimRequest(self.aim_deg))

    def nudge_aim(self, change_deg: float) -> None:
        self.aim(self.aim_deg + change_deg)

    def get_aim_deg(self) -> float:
        return self.aim_deg

    def horn(self, level: float) -> None:
        """Sound the buzzer, pitch rising (roughly) with level 0..1; 0 is silent. Call every frame."""
        self._horn_channel.set(HornRequest(level))

    def toggle_routine(self, name: str) -> None:
        """Start the named routine, or stop it if it's running. Dropped if not connected."""
        self.link.send(ToggleRoutineRequest(name))
