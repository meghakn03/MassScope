import csv
import os
from pathlib import Path
import sys

from PySide6.QtCore import QObject, Property, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication, QImage
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickImageProvider

from .calibration import MassSummary, Observation, calibrate, particle_contrast
from .camera import CameraFrame, VirtualCamera
from .detection import count_matches, detect_particles
from .simulator import Simulator


class CameraImages(QQuickImageProvider):
    def __init__(self, frame: CameraFrame):
        super().__init__(QQuickImageProvider.ImageType.Image)
        self.frame = frame

    def requestImage(self, image_id, size, requested_size):
        frame = self.frame
        image = QImage(
            frame.pixels, frame.width, frame.height, frame.width, QImage.Format.Format_Grayscale8
        ).copy()
        if size is not None:
            size.setWidth(frame.width)
            size.setHeight(frame.height)
        if requested_size.isValid() and not requested_size.isEmpty():
            return image.scaled(requested_size)
        return image


class Acquisition(QObject):
    changed = Signal()
    runningChanged = Signal()
    exportFinished = Signal(str)

    def __init__(self):
        super().__init__()
        self.simulator = Simulator()
        self.timer = QTimer(self)
        self.timer.setInterval(125)
        self.timer.timeout.connect(self._advance)
        self.camera = VirtualCamera()
        self.camera_images = CameraImages(self.camera.capture(()))
        self._markers = []
        self.observations = []
        self.calibration = None
        self.mass_summary = MassSummary()
        self._calibration_status = "Run reference calibration to estimate particle masses."
        self._matched = 0

    @Property(bool, notify=runningChanged)
    def running(self):
        return self.timer.isActive()

    @Property(int, notify=changed)
    def count(self):
        return len(self.simulator.landings)

    @Property("QVariantList", notify=changed)
    def markers(self):
        return self._markers

    @Property(int, notify=changed)
    def detected(self):
        return len(self.observations)

    @Property(int, notify=changed)
    def matched(self):
        return self._matched

    @Property(int, notify=changed)
    def frame(self):
        return self.simulator.frame

    @Property(float, notify=changed)
    def meanMass(self):
        return self.mass_summary.mean

    @Property("QVariantList", notify=changed)
    def histogram(self):
        return self.mass_summary.histogram

    @Property(int, notify=changed)
    def estimatedCount(self):
        return self.mass_summary.count

    @Property(float, notify=changed)
    def massStddev(self):
        return self.mass_summary.sample_stddev

    @Property(str, notify=changed)
    def calibrationStatus(self):
        return self._calibration_status

    @Property("QVariantList", notify=changed)
    def references(self):
        if self.calibration is None:
            return []
        return [
            {"mass": mass, "contrast": contrast}
            for mass, contrast in self.calibration.references
        ]

    @Slot()
    def runCalibration(self):
        if self.running:
            return
        try:
            calibration = calibrate()
        except ValueError as error:
            self._calibration_status = str(error)
        else:
            self.calibration = calibration
            self.mass_summary = MassSummary()
            for observation in self.observations:
                self._summarize(observation)
            self._calibration_status = (
                f"Contrast = {calibration.slope:.4f} × mass + {calibration.intercept:.2f}"
                f"   ·   R² = {calibration.r_squared:.4f}"
            )
        self.changed.emit()

    def _summarize(self, observation):
        if self.calibration is not None:
            mass = self.calibration.estimate(observation.contrast)
            if mass is not None:
                self.mass_summary.add(mass)

    @Slot()
    def start(self):
        if not self.running:
            self.timer.start()
            self.runningChanged.emit()

    @Slot()
    def stop(self):
        if self.running:
            self.timer.stop()
            self.runningChanged.emit()

    def _advance(self):
        events = self.simulator.advance()
        frame = self.camera.capture(events)
        detections = detect_particles(frame)
        self._markers = [
            {"x": (peak.x + 0.5) / frame.width, "y": (peak.y + 0.5) / frame.height}
            for peak in detections
        ]
        for peak, marker in zip(detections, self._markers):
            observation = Observation(
                self.frame, marker["x"], marker["y"], particle_contrast(frame, peak)
            )
            self.observations.append(observation)
            self._summarize(observation)
        self._matched += count_matches(frame, detections, events)
        self.camera_images.frame = frame
        self.changed.emit()

    @Slot(QUrl)
    def exportCsv(self, url):
        try:
            with Path(url.toLocalFile()).open("w", encoding="utf-8", newline="") as output:
                writer = csv.writer(output)
                writer.writerow(["frame", "x_normalized", "y_normalized", "contrast_adu", "estimated_mass_kda"])
                for observation in self.observations:
                    mass = self.calibration.estimate(observation.contrast) if self.calibration else None
                    writer.writerow([
                        observation.frame, observation.x, observation.y, round(observation.contrast, 3),
                        round(mass, 3) if mass is not None else "",
                    ])
        except (OSError, ValueError) as error:
            self.exportFinished.emit(f"Export failed. {error}")
        else:
            self.exportFinished.emit(f"Exported {self.detected:,} simulated camera detections.")


def main():
    os.environ["QT_QUICK_CONTROLS_STYLE"] = "Basic"
    app = QGuiApplication(sys.argv)
    app.setApplicationName("MassScope Studio")
    acquisition = Acquisition()
    engine = QQmlApplicationEngine()
    engine.addImageProvider("camera", acquisition.camera_images)
    engine.setInitialProperties({"acquisition": acquisition})
    engine.load(QUrl.fromLocalFile(str(Path(__file__).parent / "qml" / "Main.qml")))
    if not engine.rootObjects():
        return 1
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
