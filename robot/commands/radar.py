from framework.commands import Command
from shared.protocol import RadarReport
from station_link import StationLink
from subsystems.radar import Radar
from sweep.sweeper import RadarSweeper, SweepListener
from util.timer import Timer

POLL_SAMPLES = 1


class RadarPoll(Command):
    def __init__(self, name: str, radar: Radar, station: StationLink, period_ms: int) -> None:
        super().__init__(name, radar)
        self.radar = radar
        self.station = station
        self.period_ms = period_ms
        self._aim_deg: float | None = None  # None: leave the radar where it is
        self._period = Timer()

    def aim_at(self, degrees: float) -> None:
        self._aim_deg = degrees

    def setup(self) -> None:
        self._period.stop()  # take the first reading straight away
        self.radar.discard_samples()

    def execute(self) -> None:
        if self._aim_deg is not None:
            self.radar.set_degrees(self._aim_deg)
        if not self.station.is_connected() or not self.radar.is_settled():
            return
        if self._period.is_running() and not self._period.has_elapsed(self.period_ms):
            return
        reading = self.radar.sample(POLL_SAMPLES)
        if reading is not None:
            self._period.restart()
            self.station.send(RadarReport(reading))


class SweepRadar(Command):
    def __init__(self, name: str, radar: Radar, *listeners: SweepListener) -> None:
        requirements = [radar]
        for listener in listeners:
            requirements.extend(listener.requirements())
        super().__init__(name, *requirements)
        self.sweeper = RadarSweeper(radar)
        self.listeners = listeners

    def setup(self) -> None:
        self.sweeper.start()

    def execute(self) -> None:
        sample = self.sweeper.update()
        for listener in self.listeners:
            if sample is not None:
                listener.on_sample(sample)
            listener.update()

    def teardown(self) -> None:
        for listener in self.listeners:
            listener.on_stop()
