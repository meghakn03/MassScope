"""Produce grayscale camera frames for simulated particle landings."""

from dataclasses import dataclass
from math import exp
from random import Random
from typing import Iterable

from .simulator import Landing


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

    def __init__(self, seed: int = 61):
        self.random = Random(seed)

    def capture(self, landings: Iterable[Landing]) -> CameraFrame:
        noise = self.random.randbytes(self.WIDTH * self.HEIGHT)
        pixels = bytearray(noise.translate(self.BACKGROUND))

        for landing in landings:
            x = round(landing.x * (self.WIDTH - 1))
            y = round(landing.y * (self.HEIGHT - 1))
            amplitude = 28 + 0.36 * landing.mass_kda
            for dx, dy, weight in self.CONTRAST_PROFILE:
                column, row = x + dx, y + dy
                if 0 <= column < self.WIDTH and 0 <= row < self.HEIGHT:
                    index = row * self.WIDTH + column
                    pixels[index] = min(255, max(0, pixels[index] + round(amplitude * weight)))

        return CameraFrame(self.WIDTH, self.HEIGHT, bytes(pixels))
