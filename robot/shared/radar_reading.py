import math

from shared.robot_constants import RADAR_PLACEMENTS
from shared.vector2 import Vector2


class RadarReading:
    def __init__(self, sensor: str, azimuth_deg: float, distance_cm: float) -> None:
        if sensor not in RADAR_PLACEMENTS:
            raise ValueError("unknown radar: " + sensor)
        self.sensor = sensor
        self.azimuth_deg = azimuth_deg
        self.distance_cm = distance_cm

    @property
    def hit(self) -> Vector2:
        """Where the echo came from, in the robot frame."""
        placement = RADAR_PLACEMENTS[self.sensor]
        reach = placement.face_offset_cm + self.distance_cm
        return placement.axis + Vector2.from_polar(reach, math.radians(self.azimuth_deg))

    @property
    def range_cm(self) -> float:
        """How far the hit is from the turret pivot, rather than from the sensor."""
        return self.hit.length

    def __repr__(self) -> str:
        return "RadarReading({}, {:.0f} deg, {:.1f} cm)".format(self.sensor, self.azimuth_deg, self.distance_cm)
