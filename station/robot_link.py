import asyncio
import contextlib
import enum
import queue
import threading
import time

from shared.protocol import Message
from station.ble import HM10Client


class LinkState(enum.Enum):
    DISCONNECTED = "NO LINK"
    CONNECTING = "SEARCHING"
    CONNECTED = "CONNECTED"


class Channel:
    """One piece of state kept up to date on the robot"""

    def __init__(self, message: Message, every_s: float = 0.0) -> None:
        self._every_s = every_s
        self._lock = threading.Lock()
        self._line = message.encode()
        self._sent_at: float | None = None  # None: due on the next tick

    def set(self, message: Message) -> None:
        """Replace the message. Setting an unchanged one does nothing, so it's fine every frame."""
        line = message.encode()
        with self._lock:
            if line != self._line:
                self._line = line
                self._sent_at = None

    # ---------- link thread ----------
    def take_if_due(self, now: float) -> str | None:
        """The line to send now, if it's due, marked as sent at `now`."""
        with self._lock:
            if self._sent_at is not None and now - self._sent_at < self._every_s:
                return None
            self._sent_at = now
            return self._line

    def mark_due(self) -> None:
        with self._lock:
            self._sent_at = None


class RobotLink:
    def __init__(
        self, address: str, stop: Message, send_hz: float = 20.0, retry_s: float = 2.0, verbose: bool = False
    ) -> None:
        self.address = address
        self.verbose = verbose

        self._state = LinkState.DISCONNECTED
        self._last_error: str | None = None

        self._stop_line = stop.encode()
        self._channels: list[Channel] = []

        self._period_s = 1.0 / send_hz
        self._retry_s = retry_s

        self._outbox: queue.Queue[str] = queue.Queue()
        self._inbox: queue.Queue[str] = queue.Queue()

        self._closing = threading.Event()
        self._thread = threading.Thread(target=self._thread_main, name="robot-link", daemon=True)

    # ---------- GUI thread ----------
    def start(self) -> None:
        self._thread.start()

    def close(self, timeout_s: float = 3.0) -> None:
        """Stop the robot, disconnect, and end the thread."""
        self._closing.set()
        self._thread.join(timeout_s)

    def open_channel(self, initial: Message, every_s: float = 0.0) -> Channel:
        """A channel for state the robot should always have, starting at `initial`. See Channel."""
        channel = Channel(initial, every_s)
        self._channels.append(channel)
        return channel

    def send(self, message: Message) -> None:
        """Send a one-off message. Dropped if not connected: use a Channel for state."""
        if self._state == LinkState.CONNECTED:
            self._outbox.put(message.encode())

    def receive_all(self) -> list[str]:
        """Every line received since the last call."""
        return _drain(self._inbox)

    def get_last_error(self) -> str | None:
        """The last error that occurred, or None if no error has occurred."""
        return self._last_error

    def get_state(self) -> LinkState:
        """The current state of the link."""
        return self._state

    # ---------- link thread ----------
    def _thread_main(self) -> None:
        asyncio.run(self._run())

    async def _run(self) -> None:
        while not self._closing.is_set():
            self._state = LinkState.CONNECTING
            ble = HM10Client(self.address, on_line=self._receive)
            try:
                await ble.connect()
                _drain(self._outbox)  # anything queued before this connection is stale
                for channel in self._channels:
                    channel.mark_due()
                self._state = LinkState.CONNECTED
                self._last_error = None
                await self._pump(ble)
            except Exception as error:  # any failure here just means "try again"
                self._last_error = str(error) or type(error).__name__
            finally:
                self._state = LinkState.DISCONNECTED
                await self._disconnect(ble)
            await self._pause(self._retry_s)

    async def _pump(self, ble: HM10Client) -> None:
        while ble.connected and not self._closing.is_set():
            started = time.monotonic()
            for line in _drain(self._outbox):
                await self._send(ble, line)
            for channel in self._channels:
                if (line := channel.take_if_due(started)) is not None:
                    await self._send(ble, line)
            await asyncio.sleep(max(0.0, self._period_s - (time.monotonic() - started)))

    async def _send(self, ble: HM10Client, line: str) -> None:
        self._log("SENT", line)
        await ble.send(line)

    async def _disconnect(self, ble: HM10Client) -> None:
        if not ble.connected:
            return
        with contextlib.suppress(Exception):
            await self._send(ble, self._stop_line)
        with contextlib.suppress(Exception):
            await ble.disconnect()

    async def _pause(self, seconds: float) -> None:
        deadline = time.monotonic() + seconds
        while not self._closing.is_set() and time.monotonic() < deadline:
            await asyncio.sleep(0.1)

    def _receive(self, line: str) -> None:
        self._log("RECEIVED", line)
        self._inbox.put(line)

    def _log(self, direction: str, line: str) -> None:
        if self.verbose:
            print(direction + ": ", line)


def _drain[T](source: queue.Queue[T]) -> list[T]:
    """Get everything from the queue, return on empty"""
    items = []
    while True:
        try:
            items.append(source.get_nowait())
        except queue.Empty:
            return items
