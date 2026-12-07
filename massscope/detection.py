"""Detect bright particle cores in synthetic grayscale camera frames."""

from dataclasses import dataclass
from math import hypot
from typing import Sequence

from .camera import CameraFrame
from .simulator import Landing


@dataclass(frozen=True)
class Detection:
    x: int
    y: int
    intensity: int


def detect_particles(frame: CameraFrame) -> list[Detection]:
    width, height = frame.width, frame.height
    # The simulated background occupies grayscale levels 100–115.
    candidates = sorted(
        (index for index, value in enumerate(frame.pixels) if value >= 135),
        key=frame.pixels.__getitem__,
        reverse=True,
    )
    detections: list[Detection] = []
    for index in candidates:
        y, x = divmod(index, width)
        if any((x - peak.x) ** 2 + (y - peak.y) ** 2 <= 16 for peak in detections):
            continue

        intensity = frame.pixels[index]
        if any(
            frame.pixels[row * width + column] > intensity
            for row in range(max(0, y - 1), min(height, y + 2))
            for column in range(max(0, x - 1), min(width, x + 2))
        ):
            continue
        detections.append(Detection(x, y, intensity))
    return detections


def count_matches(
    frame: CameraFrame,
    detections: Sequence[Detection],
    landings: Sequence[Landing],
) -> int:
    """Count one-to-one matches within three pixels of a simulated landing."""
    eligible = [
        [
            index
            for index, landing in enumerate(landings)
            if hypot(
                peak.x - landing.x * (frame.width - 1),
                peak.y - landing.y * (frame.height - 1),
            ) <= 3
        ]
        for peak in detections
    ]
    matched_landings: dict[int, int] = {}

    def assign(peak_index: int, visited: set[int]) -> bool:
        for landing_index in eligible[peak_index]:
            if landing_index in visited:
                continue
            visited.add(landing_index)
            previous_peak = matched_landings.get(landing_index)
            if previous_peak is None or assign(previous_peak, visited):
                matched_landings[landing_index] = peak_index
                return True
        return False

    for peak_index in range(len(detections)):
        assign(peak_index, set())
    return len(matched_landings)
