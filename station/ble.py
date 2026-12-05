import asyncio
from collections.abc import Callable

from bleak import BleakClient, BleakScanner

CHAR_UUID = "0000ffe1-0000-1000-8000-00805f9b34fb"
DELIMITER = b"\n"
CHUNK_SIZE = 20  # HM-10 BLE packets are at most 20 bytes
CHUNK_DELAY_S = 0.03  # ~20 bytes at 9600 baud takes ~21 ms to leave the HM-10


class HM10Client:
    def __init__(self, address: str, on_line: Callable[[str], None]) -> None:
        self.address = address
        self.on_line = on_line
        self._client: BleakClient | None = None
        self._buf = b""

    @property
    def connected(self) -> bool:
        return self._client is not None and self._client.is_connected

    async def connect(self, timeout_s: float = 10.0) -> None:
        device = await BleakScanner.find_device_by_address(self.address, timeout=timeout_s)
        if device is None:
            raise ConnectionError(f"HM-10 {self.address} not found")
        self._client = BleakClient(device)
        await self._client.connect(timeout=timeout_s)
        await self._client.start_notify(CHAR_UUID, self._handle_notify)

    async def disconnect(self) -> None:
        if self._client is not None and self._client.is_connected:
            await self._client.disconnect()

    async def send(self, line: str) -> None:
        """Send one line, split into BLE-sized chunks."""
        if self._client is None or not self._client.is_connected:
            raise ConnectionError("not connected")
        data = line.encode() + DELIMITER
        for i in range(0, len(data), CHUNK_SIZE):
            await self._client.write_gatt_char(CHAR_UUID, data[i : i + CHUNK_SIZE], response=False)
            await asyncio.sleep(CHUNK_DELAY_S)

    def _handle_notify(self, _sender: object, data: bytearray) -> None:
        self._buf += bytes(data)
        while DELIMITER in self._buf:
            line, self._buf = self._buf.split(DELIMITER, 1)
            self.on_line(line.rstrip(b"\r").decode(errors="replace"))
