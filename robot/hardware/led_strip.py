import neopixel
from machine import Pin

from util.color import OFF


class LedStrip:
    """A NeoPixel strip"""

    def __init__(self, pin: int, count: int) -> None:
        self._pixels = neopixel.NeoPixel(Pin(pin), count)
        self._count = count
        self._shown = bytearray(len(self._pixels.buf))
        self._pixels.write()  # match _shown: the strip powers up in an unknown state

    def __len__(self) -> int:
        return self._count

    def __setitem__(self, index: int, color: tuple[int, int, int]) -> None:
        self._pixels[index] = color

    def position(self, index: int) -> float:
        """Where LED `index` sits along the robot: 0 at the back, 1 at the front."""
        return index / (self._count - 1) if self._count > 1 else 0.5

    def fill(self, color: tuple[int, int, int]) -> None:
        self._pixels.fill(color)

    def clear(self) -> None:
        """Turn every LED off, straight away."""
        self.fill(OFF)
        self.write()

    def write(self) -> None:
        """Push the pixels to the strip, unless it already shows them."""
        buf = self._pixels.buf
        if buf == self._shown:
            return
        self._pixels.write()
        self._shown[:] = buf
