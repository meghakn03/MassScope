"""Validate camera frames and manage simulated recovery."""

from enum import Enum
from statistics import pstdev
from typing import Optional

from .camera import CameraFrame, FOCUS_PATCH_SIZE


class Fault(Enum):
    CAMERA = "Camera timeout"
    FOCUS = "Focus drift"
    NOISE = "Excessive signal noise"


def inspect_frame(frame: Optional[CameraFrame]) -> Optional[Fault]:
    if frame is None:
        return Fault.CAMERA
    # The first row is outside the simulated sample area.
    if pstdev(frame.pixels[:frame.width]) > 10:
        return Fault.NOISE
    # A reserved checkerboard patch measures focus independently of particle count.
    signed_sum = sum(
        frame.pixels[row * frame.width + column] * (1 if (row + column) % 2 else -1)
        for row in range(1, FOCUS_PATCH_SIZE + 1)
        for column in range(FOCUS_PATCH_SIZE)
    )
    if signed_sum / (FOCUS_PATCH_SIZE ** 2) < 5:
        return Fault.FOCUS
    return None


class Recovery:
    MAX_ATTEMPTS = 3
    WAIT_TICKS = 2

    def __init__(self):
        self.pending: Optional[Fault] = None
        self.attempts = 0
        self.wait_ticks = 0

    def wait(self) -> bool:
        if self.wait_ticks:
            self.wait_ticks -= 1
            return True
        return False

    def reject(self, fault: Fault) -> bool:
        """Return whether another attempt is permitted."""
        self.pending = fault
        if self.attempts >= self.MAX_ATTEMPTS:
            return False
        self.attempts += 1
        self.wait_ticks = self.WAIT_TICKS
        return True

    def confirm(self) -> Optional[Fault]:
        recovered = self.pending
        self.reset()
        return recovered

    def reset(self):
        self.pending = None
        self.attempts = 0
        self.wait_ticks = 0
