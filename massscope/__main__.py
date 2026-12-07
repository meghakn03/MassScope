import csv
import os
from pathlib import Path
import sys

from PySide6.QtCore import QObject, Property, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication, QImage
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickImageProvider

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
        self._detected = 0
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
        return self._detected

    @Property(int, notify=changed)
    def matched(self):
        return self._matched

    @Property(int, notify=changed)
    def frame(self):
        return self.simulator.frame

    @Property(float, notify=changed)
    def meanMass(self):
        return self.simulator.total_mass / self.count if self.count else 0.0

    @Property("QVariantList", notify=changed)
    def histogram(self):
        return self.simulator.histogram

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
        self._detected += len(detections)
        self._matched += count_matches(frame, detections, events)
        self.camera_images.frame = frame
        self.changed.emit()

    @Slot(QUrl)
    def exportCsv(self, url):
        try:
            with Path(url.toLocalFile()).open("w", encoding="utf-8", newline="") as output:
                writer = csv.writer(output)
                writer.writerow(["frame", "x_normalized", "y_normalized", "synthetic_mass_kda"])
                for event in self.simulator.landings:
                    writer.writerow([event.frame, event.x, event.y, event.mass_kda])
        except (OSError, ValueError) as error:
            self.exportFinished.emit(f"Export failed. {error}")
        else:
            self.exportFinished.emit(f"Exported {self.count:,} synthetic measurements.")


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
