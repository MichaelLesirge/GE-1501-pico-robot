from shared import names
from shared.vector2 import Vector2

# ---------- drivetrain ----------
TRACK_WIDTH_CM = 12.5
MAX_WHEEL_SPEED_CM_S = 30 + 19 # close enough
MAX_TURN_RATE_RAD_S = 2 * MAX_WHEEL_SPEED_CM_S / TRACK_WIDTH_CM # robot hardly follows this, but its ok

# ---------- turret ----------
TURRET_MIN_DEG = 0.0
TURRET_MAX_DEG = 180.0
TURRET_CENTER_DEG = 90.0


# ---------- where each radar sits ----------
class RadarPlacement:
    """axis             where the radar turns (or would turn) about
    face_offset_cm   how far the sensor's face sits out from that axis"""

    def __init__(self, axis: Vector2, face_offset_cm: float = 0.0) -> None:
        self.axis = axis
        self.face_offset_cm = face_offset_cm


RADAR_PLACEMENTS = {
    names.TURRET_RADAR: RadarPlacement(Vector2(0.0, 0.0), face_offset_cm=0.0),
    names.FRONT_RADAR: RadarPlacement(Vector2(0.0, 0.0), face_offset_cm=0.0),
}
