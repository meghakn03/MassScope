import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

if os.environ.get("MASSSCOPE_TEST_QT") == "1":
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ.setdefault("QT_QUICK_BACKEND", "software")
    os.environ["QT_QUICK_CONTROLS_STYLE"] = "Basic"
    from PySide6.QtCore import QObject, QUrl
    from PySide6.QtGui import QGuiApplication

    from massscope.__main__ import Acquisition, create_engine
    from massscope.experiments import ExperimentStore


@unittest.skipUnless(os.environ.get("MASSSCOPE_TEST_QT") == "1", "set MASSSCOPE_TEST_QT=1")
class DesktopSmokeTest(unittest.TestCase):
    def test_qml_acquisition_recovery_and_report(self):
        app = QGuiApplication.instance() or QGuiApplication([])
        with TemporaryDirectory() as directory:
            root = Path(directory)
            store = ExperimentStore(root / "experiments.sqlite3")
            acquisition = Acquisition(store)
            engine = create_engine(acquisition)
            self.assertTrue(engine.rootObjects(), "MassScope QML failed to load")
            window = engine.rootObjects()[0]
            app.processEvents()

            acquisition.runCalibration()
            acquisition.runSequence()
            acquisition.injectFault("Camera timeout")
            acquisition._advance()
            self.assertEqual(acquisition.acceptedFrames, 0)
            for _ in range(acquisition.recovery.WAIT_TICKS + 80):
                acquisition._advance()
            app.processEvents()
            self.assertFalse(acquisition.running)
            self.assertEqual(acquisition.acceptedFrames, 80)
            self.assertGreater(acquisition.estimatedCount, 0)
            feed = window.findChild(QObject, "cameraFeed")
            self.assertIsNotNone(feed)
            self.assertGreater(feed.property("paintedWidth"), 0, "Camera frame did not load")
            self.assertTrue(feed.property("source").toString().endswith(f"/{acquisition.frame}"))
            self.assertTrue(any("Recovered" in event for event in acquisition.diagnosticEvents))

            window.setProperty("section", 5)
            acquisition.saveExperiment("Smoke test")
            experiment_id, _, _ = store.list()[0]
            acquisition.selectExperiment(experiment_id)
            self.assertTrue(acquisition.hasSelectedExperiment)
            report = root / "report.html"
            acquisition.exportReport(QUrl.fromLocalFile(str(report)))
            self.assertIn("Smoke test", report.read_text(encoding="utf-8"))
            window.close()
            del window, engine
