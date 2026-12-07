"""Produce grayscale camera frames for simulated particle landings."""

from dataclasses import dataclass
from math import exp
from random import Random
from typing import Iterable, Optional

from .simulator import Landing


FOCUS_PATCH_SIZE = 8


@dataclass(frozen=True)
class CameraFrame:
    width: int
    height: int
    pixels: bytes


class VirtualCamera:
    WIDTH = 320
    HEIGHT = 240
    CONTRAST_PROFILE = tuple(
        # A bright core and a weaker dark ring approximate an optical spot.
        (dx, dy, exp(-(dx * dx + dy * dy) / 4.5)
         - 0.22 * exp(-(dx * dx + dy * dy) / 18))
        for dy in range(-6, 7)
        for dx in range(-6, 7)
    )
    BACKGROUND = bytes(100 + value // 16 for value in range(256))

    NOISY_BACKGROUND = bytes(72 + value // 4 for value in range(256))

    def __init__(self, seed: int = 61):
        self.random = Random(seed)
        self.connected = True
        self.focused = True
        self.low_noise = True

    def capture_instrument_frame(self, landings: Iterable[Landing]) -> Optional[CameraFrame]:
        if not self.connected:
            return None
        return self.capture(landings)

    def capture(self, landings: Iterable[Landing]) -> CameraFrame:
        noise = self.random.randbytes(self.WIDTH * self.HEIGHT)
        levels = self.BACKGROUND if self.low_noise else self.NOISY_BACKGROUND
        pixels = bytearray(noise.translate(levels))

        for row in range(1, FOCUS_PATCH_SIZE + 1):
            for column in range(FOCUS_PATCH_SIZE):
                pixels[row * self.WIDTH + column] = (
                    96 + 20 * ((row + column) % 2) if self.focused else 106
                )

        for landing in landings:
            x = round(landing.x * (self.WIDTH - 1))
            y = round(landing.y * (self.HEIGHT - 1))
            amplitude = 28 + 0.36 * landing.mass_kda
            for dx, dy, weight in self.CONTRAST_PROFILE:
                column, row = x + dx, y + dy
                if not self.focused:
                    weight *= 0.25
                if 0 <= column < self.WIDTH and 0 <= row < self.HEIGHT:
                    index = row * self.WIDTH + column
                    pixels[index] = min(255, max(0, pixels[index] + round(amplitude * weight)))

        return CameraFrame(self.WIDTH, self.HEIGHT, bytes(pixels))
