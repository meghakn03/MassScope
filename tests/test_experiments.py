import csv
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from massscope.calibration import Observation
from massscope.experiments import Experiment, ExperimentStore, Measurement, write_csv, write_report


class ExperimentTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.store = ExperimentStore(self.root / "data" / "experiments.sqlite3")
        self.store.initialize()
        self.experiment = Experiment(
            "Demo <sample>", "2026-12-07T12:00:00+00:00", 2, 4, 2, "Linear fit",
            ("Noise & recovery",),
            (
                Measurement(Observation(1, 0.1, 0.2, 28.4), 104.2),
                Measurement(Observation(2, 0.3, 0.4, 70.5), None),
            ),
        )

    def test_snapshot_reopens_and_exports(self):
        first = self.store.save(self.experiment)
        second = self.store.save(self.experiment)
        reopened = ExperimentStore(self.store.path)
        self.assertEqual([row[0] for row in reopened.list()], [second, first])
        saved = reopened.load(first)
        self.assertEqual(saved, self.experiment)
        csv_path, report_path = self.root / "experiment.csv", self.root / "report.html"
        write_csv(csv_path, saved.measurements)
        with csv_path.open(newline="", encoding="utf-8") as output:
            self.assertEqual(
                [row["estimated_mass_kda"] for row in csv.DictReader(output)], ["104.2", ""]
            )
        write_report(report_path, saved)
        html = report_path.read_text(encoding="utf-8")
        for expected in ("<svg", "Demo &lt;sample&gt;", "Noise &amp; recovery"):
            self.assertIn(expected, html)

    def test_partial_save_rolls_back(self):
        with sqlite3.connect(self.store.path) as db:
            db.execute("""
                CREATE TRIGGER reject_second BEFORE INSERT ON measurements WHEN NEW.ordinal = 1
                BEGIN SELECT RAISE(ABORT, 'test failure'); END
            """)
        with self.assertRaises(sqlite3.IntegrityError):
            self.store.save(self.experiment)
        self.assertEqual(self.store.list(), [])
        with sqlite3.connect(self.store.path) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM measurements").fetchone()[0], 0)
