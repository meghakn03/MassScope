"""Fit the synthetic camera response and summarize estimated masses."""

from dataclasses import dataclass
from math import sqrt
from statistics import fmean

from .camera import CameraFrame, VirtualCamera
from .detection import Detection, detect_particles
from .simulator import Landing

CORE = tuple((dx, dy) for dx in range(-2, 3) for dy in range(-2, 3))
BACKGROUND = tuple(
    (dx, dy) for dx in range(-10, 11) for dy in range(-10, 11)
    if 64 <= dx * dx + dy * dy <= 100
)
REFERENCE_MASSES = (40, 90, 150, 210, 260, 310)
BIN_WIDTH_KDA = 10
BIN_COUNT = 32


def particle_contrast(frame: CameraFrame, peak: Detection) -> float:
    """Average core intensity minus the local background."""
    def mean_at(offsets):
        return fmean(
            frame.pixels[(peak.y + dy) * frame.width + peak.x + dx]
            for dx, dy in offsets
            if 0 <= peak.x + dx < frame.width and 0 <= peak.y + dy < frame.height
        )

    return mean_at(CORE) - mean_at(BACKGROUND)


@dataclass(frozen=True)
class Calibration:
    slope: float
    intercept: float
    r_squared: float
    references: tuple

    def estimate(self, contrast: float):
        mass = (contrast - self.intercept) / self.slope
        return mass if REFERENCE_MASSES[0] <= mass <= REFERENCE_MASSES[-1] else None


def calibrate() -> Calibration:
    camera = VirtualCamera(seed=173)
    references = []
    for mass in REFERENCE_MASSES:
        contrasts = []
        for _ in range(24):
            frame = camera.capture([Landing(0, 0.5, 0.5, mass)])
            peaks = detect_particles(frame)
            if len(peaks) != 1:
                raise ValueError(f"Expected one particle in the {mass} kDa reference frame.")
            contrasts.append(particle_contrast(frame, peaks[0]))
        references.append((mass, fmean(contrasts)))

    mean_mass = fmean(REFERENCE_MASSES)
    mean_contrast = fmean(contrast for _, contrast in references)
    slope = sum((mass - mean_mass) * (contrast - mean_contrast) for mass, contrast in references)
    slope /= sum((mass - mean_mass) ** 2 for mass in REFERENCE_MASSES)
    if slope <= 0:
        raise ValueError("Reference contrast must increase with mass.")
    intercept = mean_contrast - slope * mean_mass
    residual = sum((contrast - (slope * mass + intercept)) ** 2 for mass, contrast in references)
    variation = sum((contrast - mean_contrast) ** 2 for _, contrast in references)
    return Calibration(slope, intercept, 1 - residual / variation, tuple(references))


@dataclass(frozen=True)
class Observation:
    frame: int
    x: float
    y: float
    contrast: float


class MassSummary:
    def __init__(self):
        self.histogram = [0] * BIN_COUNT
        self.count = 0
        self.mean = 0.0
        self._squared_deviations = 0.0

    def add(self, mass: float):
        self.count += 1
        delta = mass - self.mean
        self.mean += delta / self.count
        self._squared_deviations += delta * (mass - self.mean)
        self.histogram[int(mass // BIN_WIDTH_KDA)] += 1

    @property
    def sample_stddev(self):
        return sqrt(self._squared_deviations / (self.count - 1)) if self.count > 1 else 0.0
