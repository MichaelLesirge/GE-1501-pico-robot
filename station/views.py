import math
from collections.abc import Callable, Iterable
from dataclasses import dataclass

import pygame

from shared import names
from shared.kinematics import DifferentialDriveWheelSpeeds, RobotVelocities
from shared.radar_reading import RadarReading
from shared.robot_constants import MAX_TURN_RATE_RAD_S, MAX_WHEEL_SPEED_CM_S
from shared.units import cm_to_foot, foot_to_cm
from shared.vector2 import Vector2
from station.telemetry import Trace

type Color = tuple[int, int, int]
type Point = tuple[float, float]
type Size = tuple[int, int]
type Marker = Callable[[pygame.Surface, Color, Point, int], None]


@dataclass(frozen=True)
class Theme:
    background: Color
    primary: Color
    secondary: Color
    grid: Color
    warning: Color


PHOSPHOR = Theme(
    background=(0, 0, 0),
    primary=(90, 255, 130),
    secondary=(40, 140, 70),
    grid=(20, 70, 35),
    warning=(255, 176, 0),
)

MONO = Theme(
    background=(16, 16, 16),
    primary=(232, 232, 232),
    secondary=(158, 158, 158),
    grid=(102, 102, 102),
    warning=(220, 90, 80),
)

THEME = MONO

BACKGROUND: Color = THEME.background
PRIMARY: Color = THEME.primary
SECONDARY: Color = THEME.secondary
GRID: Color = THEME.grid
WARNING: Color = THEME.warning

FONT_NAMES = ("consolas", "couriernew", "dejavusansmono", "liberationmono")

CONNECT_GAP_DEG = 20
MIN_RANGE_CM = 0.0001

STATUS_VALUE_MAX_CHARS = 16

PANEL_PADDING_LINES = 0.5

DRIVE_TITLE_LINES = 1.4
DRIVE_DIAGRAM_LINES = 5
DRIVE_PERCENT_LINES = 1.3

STATUS_LABEL_GAP_SIZE_REFERENCE = "  "
ANGLE_LABEL_SIZE_REFERENCE = "000"


@dataclass
class Row:
    """A label and its value, as listed in the readouts."""

    label: str
    value: str
    color: Color

    @classmethod
    def status(cls, label: str, value: str, ok: bool) -> "Row":
        """A row in the status box, which is always present."""
        return cls(label, value, PRIMARY if ok else WARNING)

    @classmethod
    def maybe(cls, label: str, value: str | None, missing_color: Color = WARNING) -> "Row":
        """A row whose value may be unknown (None): then it shows "---" in `missing_color`."""
        if value is None:
            return cls.status(label, "---", False)
        return cls.status(label, value, True)


@dataclass
class Alert:
    """A message shown big in the middle of the scope, in its own box."""

    text: str
    color: Color = WARNING


@dataclass
class DriveDisplay:
    """What the drivetrain box shows. None where the robot hasn't reported.

    source: which numbers the bars show, as the box's title says, e.g. "REQUESTED".
    bars: each motor, -1..1 and positive for forward.
    velocities: forward speed (cm/s) and turn rate (rad/s).
    """

    source: str
    percentage_bars: DifferentialDriveWheelSpeeds | None
    velocities: RobotVelocities | None


@dataclass
class Frame:
    """Everything one frame shows."""

    status_rows: list[Row]
    drive: DriveDisplay
    sweeps: dict[str, Trace]
    live: dict[str, RadarReading | None]
    aim_deg: float
    max_range_cm: float
    alerts: list[Alert]


class Fonts:
    """Monospace fonts by size, made on demand as the window changes."""

    def __init__(self) -> None:
        self._cache: dict[int, pygame.font.Font] = {}

    def get(self, size: float) -> pygame.font.Font:
        size = int(size)
        if size not in self._cache:
            self._cache[size] = pygame.font.SysFont(FONT_NAMES, size)
        return self._cache[size]


def draw_screen(surface: pygame.Surface, fonts: Fonts, frame: Frame) -> None:
    shortest_side = min(surface.get_size())
    font = fonts.get(_clamp(shortest_side / 40, 12, 20))
    alert_font = fonts.get(_clamp(shortest_side / 26, 16, 32))

    pad = round(font.get_linesize() * PANEL_PADDING_LINES)
    panels = _layout_readouts(
        surface.get_width(),
        margin=font.get_linesize(),
        status_size=_padded(_status_size(font, [row.label for row in frame.status_rows]), pad),
        sensors_size=_padded(_sensors_size(font, list(frame.live)), pad),
        drive_size=_padded(_drive_size(font), pad),
    )
    scope = _draw_radar(surface, font, frame, panels)
    for panel in panels:
        pygame.draw.rect(surface, SECONDARY, panel, 1)
    status_box, sensors_box, drive_box = (panel.inflate(-2 * pad, -2 * pad) for panel in panels)
    _draw_status(surface, font, status_box, frame.status_rows)
    _draw_sensors(surface, font, sensors_box, frame.live)
    _draw_drive(surface, font, drive_box, frame.drive)
    _draw_alerts(surface, alert_font, scope.area if scope is not None else surface.get_rect(), frame.alerts)


def _layout_readouts(
    width: int, margin: int, status_size: Size, sensors_size: Size, drive_size: Size
) -> tuple[pygame.Rect, pygame.Rect, pygame.Rect]:
    """
    Status: top-left,
    sensors: top-centre,
    drive: top-right
    (But will be stacked if the window is too narrow)
    """
    status = pygame.Rect((margin, margin), status_size)
    sensors = pygame.Rect((0, margin), sensors_size)
    drive = pygame.Rect((0, margin), drive_size)

    drive.right = width - margin
    sensors.centerx = width // 2
    if status.right + margin <= sensors.left and sensors.right + margin <= drive.left:
        return status, sensors, drive

    sensors.topleft = (margin, status.bottom + margin)  # sensors under the status
    if status.right + margin > drive.left:
        drive.topleft = (margin, sensors.bottom + margin)  # no room on the right either
    return status, sensors, drive


def _padded(size: Size, pad: int) -> Size:
    """A readout's size with room for its panel's padding on every side."""
    return size[0] + 2 * pad, size[1] + 2 * pad


# ---------------------------------------------------------------- radar
@dataclass
class Scope:
    """The radar scope on screen: a half-disc of `radius` pixels showing `max_range_cm`."""

    center: Point
    radius: float
    max_range_cm: float

    @property
    def scale(self) -> float:
        """Pixels per cm."""
        return self.radius / self.max_range_cm

    @property
    def area(self) -> pygame.Rect:
        """The box around the half-disc."""
        cx, cy = self.center
        return pygame.Rect(int(cx - self.radius), int(cy - self.radius), int(2 * self.radius), int(self.radius))

    def to_screen(self, hit: Vector2) -> Point:
        """A point in the robot frame (cm, y forward) to the screen (pixels, y down)."""
        return self.center[0] + hit.x * self.scale, self.center[1] - hit.y * self.scale

    def in_range(self, reading: RadarReading) -> bool:
        return reading.hit.y >= 0 and MIN_RANGE_CM <= reading.range_cm <= self.max_range_cm


def _draw_radar(
    surface: pygame.Surface, font: pygame.font.Font, frame: Frame, keep_clear: tuple[pygame.Rect, ...]
) -> Scope | None:
    """Draw the scope, returning where it went (None if the window is too small for one)."""
    pad = font.get_height()
    tick = pad * 0.6
    label_room = _angle_label_room(font, tick)

    rect = surface.get_rect()
    center = (rect.centerx, rect.bottom - pad)
    radius = min(rect.width / 2 - pad - label_room, center[1] - rect.top - pad - label_room)
    for box in keep_clear:  # stay clear of the readouts, labels included
        nearest = (_clamp(center[0], box.left, box.right), _clamp(center[1], box.top, box.bottom))
        radius = min(radius, math.dist(center, nearest) - label_room)
    if radius < 30:
        return None
    scope = Scope(center, radius, frame.max_range_cm)

    _grid(surface, font, scope, tick)

    turret = frame.live.get(names.TURRET_RADAR)
    if turret is not None:
        pygame.draw.line(surface, SECONDARY, center, _polar(center, radius, turret.azimuth_deg))

    dot = max(1, int(radius / 200))
    for name, trace in frame.sweeps.items():
        _trace(surface, scope, trace, int(dot * _scale_for(name)), _marker_for(name))
    for name, reading in frame.live.items():
        if reading is not None:
            _live_point(surface, scope, reading, int(dot * _scale_for(name)) + 1, _marker_for(name))

    rads = math.radians(frame.aim_deg)
    _head(surface, PRIMARY, _polar(center, radius + 2, frame.aim_deg), (-math.cos(rads), math.sin(rads)), tick * 1.3)

    size = max(5, radius / 35)
    cx, cy = center
    pygame.draw.polygon(surface, PRIMARY, [(cx, cy - 1.8 * size), (cx - size, cy), (cx + size, cy)], 1)
    return scope


def _angle_label_room(font: pygame.font.Font, tick: float) -> float:
    """How far past the scope's edge the bearing ticks and their labels reach."""
    return tick + 6 + font.size(ANGLE_LABEL_SIZE_REFERENCE)[0]


def _grid(surface: pygame.Surface, font: pygame.font.Font, scope: Scope, tick: float) -> None:
    center, radius = scope.center, scope.radius
    cx, cy = center
    feet = int(cm_to_foot(scope.max_range_cm) + 1e-6)
    for foot in range(1, feet + 1):
        ring = foot_to_cm(foot) * scope.scale
        pygame.draw.circle(
            surface, SECONDARY if foot == feet else GRID, center, ring, width=1, draw_top_left=True, draw_top_right=True
        )
        _text(surface, font, f"{foot}'", SECONDARY, bottomright=(cx + ring - 3, cy - 2))
    pygame.draw.line(surface, SECONDARY, _polar(center, radius, 180), _polar(center, radius, 0))
    pygame.draw.line(surface, GRID, center, (cx, cy - radius))  # dead ahead

    label_radius = radius + _angle_label_room(font, tick) - font.size(ANGLE_LABEL_SIZE_REFERENCE)[0] / 2
    for degrees in range(0, 181, 10):
        major = degrees % 30 == 0
        outer = radius + (tick if major else tick / 2)
        pygame.draw.line(surface, SECONDARY, _polar(center, radius, degrees), _polar(center, outer, degrees))
        if major:
            _text(surface, font, f"{degrees:03d}", SECONDARY, center=_polar(center, label_radius, degrees))


def _trace(surface: pygame.Surface, scope: Scope, trace: Trace, dot: int, marker: Marker) -> None:
    """Join neighbouring sweep readings, then mark each one on top. A reading
    with nothing in range breaks the line, like a gap in a coastline."""
    previous: tuple[float, RadarReading, Point] | None = None
    marks: list[tuple[float, Point]] = []
    for freshness, reading in trace:
        if not scope.in_range(reading):
            previous = None
            continue
        position = scope.to_screen(reading.hit)
        if previous is not None and reading.azimuth_deg - previous[1].azimuth_deg <= CONNECT_GAP_DEG:
            pygame.draw.line(surface, _fade(min(freshness, previous[0])), previous[2], position, 2)
        previous = (freshness, reading, position)
        marks.append((freshness, position))
    for freshness, position in marks:
        marker(surface, _fade(freshness), position, dot)


def _live_point(surface: pygame.Surface, scope: Scope, reading: RadarReading, size: int, marker: Marker) -> None:
    """A current reading, bright. Nothing in range: dim, pinned to the rim in that direction."""
    hit = reading.hit
    reach = hit.length
    if hit.y < 0 or reach < MIN_RANGE_CM:
        return
    if reach > scope.max_range_cm:
        marker(surface, SECONDARY, scope.to_screen(hit.scale_to_length(scope.max_range_cm)), size)
    else:
        marker(surface, PRIMARY, scope.to_screen(hit), size)


def _marker_for(name: str) -> Marker:
    return _square if name == names.FRONT_RADAR else _dot


def _scale_for(name: str) -> float:
    """Marker size multiplier: the hollow front square needs to be bigger to read."""
    return 3.0 if name == names.FRONT_RADAR else 1.0


def _dot(surface: pygame.Surface, color: Color, position: Point, size: int) -> None:
    pygame.draw.circle(surface, color, position, size)


def _square(surface: pygame.Surface, color: Color, position: Point, size: int) -> None:
    side = 2 * size + 2
    pygame.draw.rect(surface, color, (position[0] - side / 2, position[1] - side / 2, side, side), 2)


def _fade(freshness: float) -> Color:
    return _mix(SECONDARY, PRIMARY, freshness)


# ---------------------------------------------------------------- top-left: status
def _status_size(font: pygame.font.Font, labels: list[str]) -> Size:
    width = _table_width(font, labels, ["M" * STATUS_VALUE_MAX_CHARS])
    return width, (1 + len(labels)) * font.get_linesize()  # title, rows


def _draw_status(surface: pygame.Surface, font: pygame.font.Font, box: pygame.Rect, rows: list[Row]) -> None:
    _text(surface, font, "STATUS", SECONDARY, topleft=box.topleft)
    shortened = [Row(row.label, _shorten(row.value, STATUS_VALUE_MAX_CHARS), row.color) for row in rows]
    _draw_rows(surface, font, (box.left, box.top + font.get_linesize()), shortened)


# ---------------------------------------------------------------- top centre: sensors


def _sensor_value(reading: RadarReading | None) -> str:
    if reading is None:
        return "---"
    return f"{reading.azimuth_deg:3.0f}°  {cm_to_foot(reading.distance_cm):6.2f} FT"


def _sensors_size(font: pygame.font.Font, sensor_names: list[str]) -> Size:
    labels = [name.upper() for name in sensor_names]
    width = font.get_height() + _table_width(font, labels, ["180°  999.99 FT"])  # marker gutter, table
    return width, (1 + len(labels)) * font.get_linesize()  # title, rows


def _draw_sensors(
    surface: pygame.Surface, font: pygame.font.Font, box: pygame.Rect, live: dict[str, RadarReading | None]
) -> None:
    """Angle and measured distance for each sensor, in feet. The marker next to
    each name matches the one on the scope, so this doubles as the legend."""
    line = font.get_linesize()
    gutter = font.get_height()
    _text(surface, font, "RANGE", SECONDARY, topleft=box.topleft)
    top = box.top + line
    for i, name in enumerate(live):
        middle = (box.left + gutter / 3, top + i * line + font.get_height() / 2)
        _marker_for(name)(surface, PRIMARY, middle, max(3, gutter // 5))
    rows = [Row(name.upper(), _sensor_value(reading), PRIMARY) for name, reading in live.items()]
    _draw_rows(surface, font, (box.left + gutter, top), rows)


# ---------------------------------------------------------------- top-right: drivetrain
def _drive_rows(velocities: RobotVelocities | None) -> list[Row]:
    if velocities is None:
        return [Row("FORWARD", "---", SECONDARY), Row("TURN", "---", SECONDARY)]
    return [
        Row("FORWARD", f"{velocities.vx:6.2f} cm/s", PRIMARY),
        Row("TURN", f"{velocities.omega:6.2f} rad/s", PRIMARY),
    ]


def _drive_size(font: pygame.font.Font) -> Size:
    widest = _drive_rows(RobotVelocities(-MAX_WHEEL_SPEED_CM_S, -MAX_TURN_RATE_RAD_S))  # fastest either way
    width = _table_width(font, [row.label for row in widest], [row.value for row in widest])
    lines = DRIVE_TITLE_LINES + DRIVE_DIAGRAM_LINES + DRIVE_PERCENT_LINES + len(widest)
    return width, int(lines * font.get_linesize())


def _draw_drive(
    surface: pygame.Surface,
    font: pygame.font.Font,
    box: pygame.Rect,
    drive: DriveDisplay,
) -> None:
    line = font.get_linesize()
    _text(surface, font, f"DRIVE{STATUS_LABEL_GAP_SIZE_REFERENCE}{drive.source}", SECONDARY, topleft=box.topleft)

    diagram_top = int(box.top + DRIVE_TITLE_LINES * line)
    diagram_height = DRIVE_DIAGRAM_LINES * line
    bar_width = max(8, int(line * 0.7))
    inset = max(0, (font.size("+100")[0] - bar_width) // 2)  # keep the percentages inside the box
    left_bar = pygame.Rect(box.left + inset, diagram_top, bar_width, diagram_height)
    right_bar = pygame.Rect(box.right - inset - bar_width, diagram_top, bar_width, diagram_height)
    _bar(surface, font, left_bar, drive.percentage_bars.left if drive.percentage_bars is not None else None)
    _bar(surface, font, right_bar, drive.percentage_bars.right if drive.percentage_bars is not None else None)
    middle = pygame.Rect(left_bar.right, diagram_top, right_bar.left - left_bar.right, diagram_height)
    _robot(surface, middle, drive.velocities)

    rows_top = diagram_top + diagram_height + DRIVE_PERCENT_LINES * line
    _draw_rows(surface, font, (box.left, rows_top), _drive_rows(drive.velocities))


def _bar(surface: pygame.Surface, font: pygame.font.Font, rect: pygame.Rect, fraction: float | None) -> None:
    """Fills up from the middle for forward, down for reverse; percentage underneath.
    None (no data) leaves it empty."""
    pygame.draw.rect(surface, SECONDARY, rect, 1)
    pygame.draw.line(surface, SECONDARY, (rect.left - 3, rect.centery), (rect.right + 2, rect.centery))
    if fraction is None:
        _text(surface, font, "---", SECONDARY, midtop=(rect.centerx, rect.bottom + 3))
        return
    fraction = _clamp(fraction, -1.0, 1.0)
    fill = int(abs(fraction) * (rect.height / 2 - 2))
    if fill > 0:
        top = rect.centery - fill if fraction > 0 else rect.centery
        pygame.draw.rect(surface, PRIMARY, (rect.left + 2, top, rect.width - 4, fill))
    _text(surface, font, f"{fraction * 100:+.0f}", PRIMARY, midtop=(rect.centerx, rect.bottom + 3))


def _robot(surface: pygame.Surface, area: pygame.Rect, velocities: RobotVelocities | None) -> None:
    """The robot from above: an arrow for forward speed, one curving over it for
    turning. Just the robot when there's no data."""
    size = min(area.width, area.height) / 2  # how far the drawing may reach from the centre
    if size < 12:
        return
    cx, cy = area.center

    body = pygame.Rect(0, 0, int(size * 0.5), int(size * 0.75))
    body.center = (cx, cy)
    pygame.draw.rect(surface, SECONDARY, body, 1)
    wheel_width = max(3, body.width // 5)
    for side in (-1, 1):
        wheel = pygame.Rect(0, 0, wheel_width, body.height // 2)
        wheel.center = (int(cx + side * (body.width / 2 + wheel_width / 2 + 1)), cy)
        pygame.draw.rect(surface, SECONDARY, wheel)
    if velocities is None:
        return

    head = max(6, size * 0.2)
    forward = _clamp(velocities.vx / MAX_WHEEL_SPEED_CM_S, -1.0, 1.0)
    if abs(forward) > 0.01:
        _arrow(surface, PRIMARY, (cx, cy), (cx, cy - forward * size * 0.72), 2, head)
    turn = _clamp(velocities.omega / MAX_TURN_RATE_RAD_S, -1.0, 1.0)
    if abs(turn) > 0.01:
        _turn_arrow(surface, PRIMARY, (cx, cy), size * 0.92, turn, 2, head)


# ---------------------------------------------------------------- arrows
def _arrow(surface: pygame.Surface, color: Color, start: Point, end: Point, width: int, head: float) -> None:
    """A straight arrow. The shaft stops where the head begins, so it never pokes past it."""
    length = math.dist(start, end)
    if length < 2:
        return
    head = min(head, length * 0.5)
    direction = _unit(start, end)
    base = (end[0] - direction[0] * head, end[1] - direction[1] * head)
    pygame.draw.line(surface, color, start, base, width)
    _head(surface, color, end, direction, head)


def _turn_arrow(
    surface: pygame.Surface, color: Color, center: Point, radius: float, turn: float, width: int, head: float
) -> None:
    """An arc centred over the top of the robot; counter-clockwise for a left turn."""
    direction = 1 if turn > 0 else -1
    span = max(abs(turn) * math.pi * 1.5, 1.5 * head / radius)
    start = math.pi / 2 - direction * span / 2
    end = math.pi / 2 + direction * span / 2
    shaft_end = end - direction * head / radius
    pygame.draw.lines(surface, color, False, _arc_points(center, radius, start, shaft_end), width)
    tip = _on_circle(center, radius, end)
    _head(surface, color, tip, _unit(_on_circle(center, radius, shaft_end), tip), head)


def _head(surface: pygame.Surface, color: Color, tip: Point, direction: Point, length: float) -> None:
    """A filled arrowhead with its point at `tip`, pointing along the unit vector `direction`."""
    ux, uy = direction
    base_x, base_y = tip[0] - ux * length, tip[1] - uy * length
    half = length * 0.45
    pygame.draw.polygon(
        surface, color, [tip, (base_x - uy * half, base_y + ux * half), (base_x + uy * half, base_y - ux * half)]
    )


def _arc_points(center: Point, radius: float, start: float, stop: float) -> list[Point]:
    steps = max(2, int(abs(stop - start) * radius / 4) + 1)
    return [_on_circle(center, radius, start + (stop - start) * i / (steps - 1)) for i in range(steps)]


# ---------------------------------------------------------------- centre: alerts
def _draw_alerts(surface: pygame.Surface, font: pygame.font.Font, area: pygame.Rect, alerts: list[Alert]) -> None:
    """Each alert in its own box, in its own colour, stacked and centred in `area`.
    Text too wide for the area is cut short."""
    if not alerts:
        return
    line = font.get_linesize()
    pad = line // 3
    spacing = pad  # between boxes
    max_chars = max(4, (area.width - 2 * pad) // font.size("M")[0])  # the font is monospace

    box_height = line + 2 * pad
    top = area.centery - (len(alerts) * box_height + (len(alerts) - 1) * spacing) // 2
    for alert in alerts:
        text = _shorten(alert.text, max_chars)
        box = pygame.Rect(0, top, font.size(text)[0] + 2 * pad, box_height)
        box.centerx = area.centerx
        pygame.draw.rect(surface, BACKGROUND, box)
        pygame.draw.rect(surface, alert.color, box, 2)
        _text(surface, font, text, alert.color, center=box.center)
        top += box_height + spacing


# ---------------------------------------------------------------- tables
def _table_width(font: pygame.font.Font, labels: Iterable[str], values: Iterable[str]) -> int:
    """Width of a label column and a value column, laid out as _draw_rows lays them out."""
    return _widest(font, labels) + font.size(STATUS_LABEL_GAP_SIZE_REFERENCE)[0] + _widest(font, values)


def _draw_rows(surface: pygame.Surface, font: pygame.font.Font, topleft: Point, rows: list[Row]) -> None:
    """One row per line: dim labels, then the values lined up after the longest label."""
    left, top = topleft
    line = font.get_linesize()
    value_x = left + _widest(font, (row.label for row in rows)) + font.size(STATUS_LABEL_GAP_SIZE_REFERENCE)[0]
    for i, row in enumerate(rows):
        y = top + i * line
        _text(surface, font, row.label, SECONDARY, topleft=(left, y))
        _text(surface, font, row.value, row.color, topleft=(value_x, y))


def _widest(font: pygame.font.Font, texts: Iterable[str]) -> int:
    return max((font.size(text)[0] for text in texts), default=0)


# ---------------------------------------------------------------- helpers
def _text(surface: pygame.Surface, font: pygame.font.Font, text: str, color: Color, **position: Point) -> None:
    """Draw text anchored like a Rect attribute, e.g. topleft=(x, y)."""
    image = font.render(text, True, color)
    surface.blit(image, image.get_rect(**position))


def _shorten(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 3] + "..."


def _on_circle(center: Point, radius: float, rads: float) -> Point:
    """Rounded to whole pixels: pygame truncates floats, so sin(pi) ~ 1e-16 would
    otherwise put the 180 degree tick a pixel above the baseline."""
    return round(center[0] + radius * math.cos(rads)), round(center[1] - radius * math.sin(rads))


def _polar(center: Point, radius: float, degrees: float) -> Point:
    return _on_circle(center, radius, math.radians(degrees))


def _unit(start: Point, end: Point) -> Point:
    length = math.dist(start, end) or 1.0
    return (end[0] - start[0]) / length, (end[1] - start[1]) / length


def _mix(a: Color, b: Color, t: float) -> Color:
    t = _clamp(t, 0.0, 1.0)
    return (int(a[0] + (b[0] - a[0]) * t), int(a[1] + (b[1] - a[1]) * t), int(a[2] + (b[2] - a[2]) * t))


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))
