from framework.commands import Command
from hardware.buzzer import Buzzer
from shared import names
from station_link import StationLink
from util.math_util import clamp

LOW_HZ = 60
HIGH_HZ = 1200


class Horn(Command):
    def __init__(self, buzzer: Buzzer, station: StationLink) -> None:
        super().__init__(names.HORN, buzzer)
        self.buzzer = buzzer
        self.station = station
        self._level = 0.0

    def set_level(self, level: float) -> None:
        self._level = clamp(level, 0.0, 1.0)

    def setup(self) -> None:
        self.buzzer.off()

    def execute(self) -> None:
        if self._level <= 0 or not self.station.is_connected():
            # Be quiet when disconnected or when the level is zero
            self.buzzer.off()
            return
        self.buzzer.tone(int(LOW_HZ * (HIGH_HZ / LOW_HZ) ** self._level))

    def teardown(self) -> None:
        self.buzzer.off()
