"""The robot's end of the conversation with the control station."""

from hardware.hm10 import HM10
from shared.protocol import Message, MessageDispatcher
from util.timer import Timeout, Timer

CONNECTION_TIMEOUT_MS = 1000  # the station counts as gone after this long without a message


class StationLink:
    def __init__(self, transport: HM10) -> None:
        self._transport = transport
        self._dispatcher = MessageDispatcher()
        self._heard_from = Timeout(CONNECTION_TIMEOUT_MS)
        self._last_state: dict[str, tuple[str, Timer]] = {}  # KIND -> (line last sent, time since)

    def on(self, message_class: type, handler) -> None:
        """Call handler(message) for every `message_class` the station sends."""
        self._dispatcher.register(message_class, handler)

    def poll(self) -> None:
        """Handle everything that has arrived. Call once per loop."""
        for line in self._transport.poll():
            if self._dispatcher.dispatch(line):
                self._heard_from.refresh()

    def is_connected(self) -> bool:
        """True while the station is sending us messages."""
        return self._heard_from.is_fresh()

    def send(self, message: Message) -> None:
        if self.is_connected():
            self._transport.send(message.encode())

    def send_state(self, message: Message, refresh_ms: int, min_gap_ms: int = 0) -> None:
        """For messages describing the robot's current state, offered every loop"""
        if not self.is_connected():
            self._last_state.clear()  # say hello again as soon as the station is back
            return
        line = message.encode()
        last = self._last_state.get(message.KIND)
        if last is None:
            since = Timer()
        else:
            last_line, since = last
            changed = line != last_line
            if not (since.has_elapsed(refresh_ms) or (changed and since.has_elapsed(min_gap_ms))):
                return
        self._transport.send(line)
        since.restart()
        self._last_state[message.KIND] = (line, since)
