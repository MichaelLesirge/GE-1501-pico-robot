from shared.kinematics import DifferentialDriveWheelSpeeds, RobotVelocities
from shared.radar_reading import RadarReading


class Message:
    """One kind of line. Subclasses should set KIND and FIELD_COUNT and convert to and from fields."""

    KIND = ""
    FIELD_COUNT = 0

    def fields(self) -> list[str]:
        """This message's fields, as the strings that go on the wire."""
        raise NotImplementedError

    @classmethod
    def from_fields(cls, fields: list[str]) -> "Message":
        """Build one from its wire fields (already checked to be FIELD_COUNT long).

        Raises ValueError if they don't make sense.
        """
        raise NotImplementedError

    def encode(self) -> str:
        return ",".join([self.KIND] + self.fields())

    @classmethod
    def decode(cls, fields: list[str]) -> "Message":
        if len(fields) != cls.FIELD_COUNT:
            raise ValueError("{} expects {} fields, got {}".format(cls.KIND, cls.FIELD_COUNT, len(fields)))
        return cls.from_fields(fields)


class MessageDispatcher:
    """Turns incoming lines into Messages and hands each one to the handler for its type"""

    def __init__(self) -> None:
        self._routes = {}  # KIND -> (message class, handler)

    def register(self, message_class, handler) -> None:
        """Call handler(message) for every `message_class` that arrives."""
        self._routes[message_class.KIND] = (message_class, handler)

    def dispatch(self, line: str) -> bool:
        """Handle one line. True if it was a message we understood."""
        parts = line.strip().split(",")
        route = self._routes.get(parts[0])
        if route is None:
            return False
        message_class, handler = route
        try:
            message = message_class.decode(parts[1:])
        except ValueError:
            return False
        handler(message)
        return True



# ---------- laptop to robot ----------
class DriveRequest(Message):
    """How the driver wants the robot to move."""

    KIND = "D"
    FIELD_COUNT = 2

    def __init__(self, velocities: RobotVelocities) -> None:
        self.velocities = velocities

    def fields(self) -> list[str]:
        return ["{:.1f}".format(self.velocities.vx), "{:.2f}".format(self.velocities.omega)]

    @classmethod
    def from_fields(cls, fields: list[str]) -> "DriveRequest":
        return cls(RobotVelocities(float(fields[0]), float(fields[1])))


class AimRequest(Message):
    """Where to point the turret while it's aimed by hand: 0 = right, 90 = forward, 180 = left."""

    KIND = "A"
    FIELD_COUNT = 1

    def __init__(self, degrees: float) -> None:
        self.degrees = degrees

    def fields(self) -> list[str]:
        return ["{:.0f}".format(self.degrees)]

    @classmethod
    def from_fields(cls, fields: list[str]) -> "AimRequest":
        return cls(float(fields[0]))


class ToggleRoutineRequest(Message):
    """Start a routine by name (see shared.names), or stop it if it's already running."""

    KIND = "R"
    FIELD_COUNT = 1

    def __init__(self, name: str) -> None:
        self.name = name

    def fields(self) -> list[str]:
        return [self.name]

    @classmethod
    def from_fields(cls, fields: list[str]) -> "ToggleRoutineRequest":
        return cls(fields[0])


class HornRequest(Message):
    """How hard the horn is pressed, 0 (silent) to 1 (all the way)."""

    KIND = "H"
    FIELD_COUNT = 1

    def __init__(self, level: float) -> None:
        self.level = level

    def fields(self) -> list[str]:
        return ["{:.2f}".format(self.level)]

    @classmethod
    def from_fields(cls, fields: list[str]) -> "HornRequest":
        return cls(float(fields[0]))


# ---------- robot -> laptop ----------
class RadarReport(Message):
    """A radar reading."""

    KIND = "P"
    FIELD_COUNT = 3

    def __init__(self, reading: RadarReading) -> None:
        self.reading = reading

    def fields(self) -> list[str]:
        reading = self.reading
        return [reading.sensor, "{:.0f}".format(reading.azimuth_deg), "{:.1f}".format(reading.distance_cm)]

    @classmethod
    def from_fields(cls, fields: list[str]) -> "RadarReport":
        return cls(RadarReading(fields[0], float(fields[1]), float(fields[2])))


class RobotStatus(Message):
    """The name of the command running on each part of the robot."""

    KIND = "S"
    FIELD_COUNT = 3

    def __init__(self, drive: str, turret: str, leds: str) -> None:
        self.drive = drive
        self.turret = turret
        self.leds = leds

    def fields(self) -> list[str]:
        return [self.drive, self.turret, self.leds]

    @classmethod
    def from_fields(cls, fields: list[str]) -> "RobotStatus":
        return cls(fields[0], fields[1], fields[2])


class DrivetrainReport(Message):
    """What each motor is doing, -1..1 and positive for forward."""

    KIND = "M"
    FIELD_COUNT = 4

    def __init__(self, requested: DifferentialDriveWheelSpeeds, applied: DifferentialDriveWheelSpeeds) -> None:
        self.requested = requested
        self.applied = applied

    def fields(self) -> list[str]:
        values = (self.requested.left, self.requested.right, self.applied.left, self.applied.right)
        return ["{:.2f}".format(value) for value in values]

    @classmethod
    def from_fields(cls, fields: list[str]) -> "DrivetrainReport":
        left_requested, right_requested, left_applied, right_applied = (float(field) for field in fields)
        return cls(
            DifferentialDriveWheelSpeeds(left_requested, right_requested),
            DifferentialDriveWheelSpeeds(left_applied, right_applied),
        )
