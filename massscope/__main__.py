from datetime import datetime, timezone
import os
from pathlib import Path
import sqlite3
import sys

from PySide6.QtCore import QObject, Property, QStandardPaths, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication, QImage
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickImageProvider

from .calibration import MassSummary, Observation, calibrate, particle_contrast
from .camera import CameraFrame, VirtualCamera
from .detection import count_matches, detect_particles
from .diagnostics import Fault, Recovery, inspect_frame
from .experiments import Experiment, ExperimentStore, Measurement, display_date, write_csv, write_report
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
    diagnosticsChanged = Signal()
    experimentsChanged = Signal()
    selectionChanged = Signal()

    def __init__(self, store: ExperimentStore):
        super().__init__()
        self.store = store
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
        self._accepted_landings = 0
        self._frame = 0
        self.recovery = Recovery()
        self._fault_queued = None
        self._diagnostics_status = "Ready"
        self._events = []
        self._sequence_remaining = 0
        self._accepted_frames = 0
        self._experiments = []
        self._selected_experiment = None
        self._storage_status = ""
        try:
            self.store.initialize()
            self._refresh_experiments()
        except (OSError, sqlite3.Error) as error:
            self._storage_status = f"Experiment storage unavailable. {error}"

    @Property(bool, notify=runningChanged)
    def running(self):
        return self.timer.isActive()

    @Property(int, notify=changed)
    def count(self):
        return self._accepted_landings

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
        return self._frame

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

    @Property(str, notify=diagnosticsChanged)
    def diagnosticsStatus(self):
        return self._diagnostics_status

    @Property("QStringList", notify=diagnosticsChanged)
    def diagnosticEvents(self):
        return self._events

    @Property(bool, notify=diagnosticsChanged)
    def canInjectFault(self):
        return self._fault_queued is None and self.recovery.pending is None

    def _log(self, message):
        self._diagnostics_status = message
        self._events = [message, *self._events[:29]]
        self.diagnosticsChanged.emit()

    @Slot(str)
    def injectFault(self, kind):
        if not self.running or not self.canInjectFault:
            return
        self._fault_queued = Fault(kind)
        self._log(f"Queued: {self._fault_queued.value}.")

    def _apply_fault(self, fault):
        self.camera.connected = fault is not Fault.CAMERA
        self.camera.focused = fault is not Fault.FOCUS
        self.camera.low_noise = fault is not Fault.NOISE

    @Slot()
    def start(self):
        if not self.running:
            if self.recovery.attempts >= self.recovery.MAX_ATTEMPTS:
                self.recovery.reset()
                self._apply_fault(None)
                self._log("Camera reset. Checking the next frame.")
            self.timer.start()
            self.runningChanged.emit()

    @Slot()
    def runSequence(self):
        if self.running:
            return
        self._sequence_remaining = 80
        self._log("Automated acquisition started. Target: 80 accepted frames.")
        self.start()

    @Slot()
    def stop(self):
        if self.running:
            self.timer.stop()
            if self._sequence_remaining:
                self._sequence_remaining = 0
                self._log("Automated acquisition ended before reaching its target.")
            self.runningChanged.emit()

    def _advance(self):
        if self.recovery.wait():
            return
        if self.recovery.pending is not None:
            self._apply_fault(None)
        if self._fault_queued is not None:
            self._apply_fault(self._fault_queued)
            self._fault_queued = None

        events = self.simulator.advance()
        frame = self.camera.capture_instrument_frame(events)
        fault = inspect_frame(frame)
        if fault is not None:
            if self.recovery.reject(fault):
                self._log(f"{fault.value}. Frame discarded. Recovery attempt {self.recovery.attempts}.")
            else:
                self._log(f"{fault.value}. Recovery failed. Acquisition stopped.")
                self.stop()
            return
        recovered = self.recovery.confirm()
        self._frame = self.simulator.frame
        self._accepted_landings += len(events)
        self._accepted_frames += 1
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
        if recovered is not None:
            self._log(f"Recovered from {recovered.value.lower()}. Acquisition resumed.")
        if self._sequence_remaining:
            self._sequence_remaining -= 1
            if not self._sequence_remaining:
                self._log("Automated acquisition complete. 80 frames accepted.")
                self.stop()

    @Property(int, notify=changed)
    def acceptedFrames(self):
        return self._accepted_frames

    @Property("QVariantList", notify=experimentsChanged)
    def experiments(self):
        return self._experiments

    @Property(str, notify=experimentsChanged)
    def storageStatus(self):
        return self._storage_status

    @Property(bool, notify=selectionChanged)
    def hasSelectedExperiment(self):
        return self._selected_experiment is not None

    @Property(str, notify=selectionChanged)
    def selectedSummary(self):
        experiment = self._selected_experiment
        if experiment is None:
            return ""
        summary = experiment.summarize()
        mean = f" · Mean {summary.mean:.1f} kDa" if summary.count else ""
        return (
            f"{experiment.accepted_frames} accepted frames · {len(experiment.measurements)} detections"
            f" · {summary.count} calibrated estimates{mean}"
        )

    def _refresh_experiments(self):
        self._experiments = [
            {"experimentId": experiment_id, "label": f"{name} · {display_date(saved_at)}"}
            for experiment_id, name, saved_at in self.store.list()
        ]
        self.experimentsChanged.emit()

    def _measurements(self):
        for observation in self.observations:
            mass = self.calibration.estimate(observation.contrast) if self.calibration else None
            yield Measurement(observation, mass)

    @Slot(str)
    def saveExperiment(self, name):
        name = name.strip()
        if self.running or not self._accepted_frames or not name:
            return
        experiment = Experiment(
            name, datetime.now(timezone.utc).isoformat(), self._accepted_frames,
            self._accepted_landings, self._matched,
            self._calibration_status if self.calibration else "Unavailable",
            tuple(self._events), tuple(self._measurements()),
        )
        try:
            self.store.initialize()
            self.store.save(experiment)
            self._storage_status = ""
            self._refresh_experiments()
        except (OSError, sqlite3.Error) as error:
            self.exportFinished.emit(f"Could not save or refresh experiments. {error}")
        else:
            self.exportFinished.emit(f"Saved experiment “{name}”.")

    @Slot(int)
    def selectExperiment(self, experiment_id):
        self._selected_experiment = None
        if experiment_id > 0:
            try:
                self._selected_experiment = self.store.load(experiment_id)
            except (OSError, ValueError, sqlite3.Error) as error:
                self.exportFinished.emit(f"Could not open experiment. {error}")
        self.selectionChanged.emit()

    def _export(self, url, writer, data):
        try:
            path = Path(url.toLocalFile())
            if path.resolve() == self.store.path.resolve():
                raise ValueError("Choose a location outside the experiment database.")
            writer(path, data)
        except (OSError, ValueError) as error:
            self.exportFinished.emit(f"Export failed. {error}")
        else:
            self.exportFinished.emit(f"Exported {path.name}.")

    @Slot(QUrl)
    def exportCsv(self, url):
        self._export(url, write_csv, self._measurements())

    @Slot(QUrl)
    def exportSavedCsv(self, url):
        if self._selected_experiment is not None:
            self._export(url, write_csv, self._selected_experiment.measurements)

    @Slot(QUrl)
    def exportReport(self, url):
        if self._selected_experiment is not None:
            self._export(url, write_report, self._selected_experiment)


def create_engine(acquisition):
    engine = QQmlApplicationEngine()
    engine.addImageProvider("camera", acquisition.camera_images)
    engine.setInitialProperties({"acquisition": acquisition})
    engine.load(QUrl.fromLocalFile(str(Path(__file__).parent / "qml" / "Main.qml")))
    return engine


def main():
    os.environ["QT_QUICK_CONTROLS_STYLE"] = "Basic"
    app = QGuiApplication(sys.argv)
    app.setApplicationName("MassScope Studio")
    data_dir = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation))
    acquisition = Acquisition(ExperimentStore(data_dir / "experiments.sqlite3"))
    engine = create_engine(acquisition)
    if not engine.rootObjects():
        return 1
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
