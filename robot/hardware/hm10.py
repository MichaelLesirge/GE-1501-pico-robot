from machine import UART, Pin

DELIMITER = b"\n"
MAX_BUFFER = 1024


class HM10:
    """
    The HM-10 Bluetooth module on a UART: newline-delimited text lines in and out.
    """

    def __init__(self, uart_id: int, tx: int, rx: int, baudrate: int) -> None:
        # txbuf lets send() hand bytes to an interrupt-driven buffer and return
        # straight away, instead of waiting ~1 ms per byte at 9600 baud.
        self._uart = UART(uart_id, baudrate=baudrate, tx=Pin(tx), rx=Pin(rx), rxbuf=512, txbuf=512)
        self._buf = b""

    def send(self, line: str) -> None:
        self._uart.write(line.encode() + DELIMITER)

    def poll(self) -> list[str]:
        """Every complete line that has arrived since the last call. Never blocks."""
        if self._uart.any():
            data = self._uart.read()
            if data:
                self._buf = (self._buf + data)[-MAX_BUFFER:]

        lines = []
        while DELIMITER in self._buf:
            line, self._buf = self._buf.split(DELIMITER, 1)
            try:
                lines.append(line.rstrip(b"\r").decode())
            except UnicodeError:
                pass  # a garbled line (dropped anyway)
        return lines
