"""Generate illustrative particle landing events for the desktop demo."""

from dataclasses import dataclass
from random import Random


@dataclass(frozen=True)
class Landing:
    frame: int
    x: float
    y: float
    mass_kda: float


class Simulator:
    BIN_WIDTH_KDA = 10
    BIN_COUNT = 32

    def __init__(self, seed: int = 48):
        self.random = Random(seed)
        self.frame = 0
        self.landings: list[Landing] = []
        self.histogram = [0] * self.BIN_COUNT
        self.total_mass = 0.0

    def advance(self) -> list[Landing]:
        self.frame += 1
        events = []
        for _ in range(self.random.randrange(5)):
            center, spread = self.random.choices(
                [(105, 12), (167, 15), (228, 17)], weights=[45, 38, 17]
            )[0]
            mass = round(self.random.gauss(center, spread), 2)
            if not 0 <= mass < self.BIN_COUNT * self.BIN_WIDTH_KDA:
                continue
            event = Landing(
                self.frame,
                self.random.uniform(0.04, 0.96),
                self.random.uniform(0.06, 0.94),
                mass,
            )
            events.append(event)
            self.landings.append(event)
            self.total_mass += mass
            self.histogram[int(mass / self.BIN_WIDTH_KDA)] += 1
        return events
