"""Persist immutable experiment snapshots and export their results."""

import csv
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime
from html import escape
import json
from pathlib import Path
import sqlite3
from typing import Optional

from .calibration import BIN_WIDTH_KDA, MassSummary, Observation


@dataclass(frozen=True)
class Measurement:
    observation: Observation
    mass: Optional[float]


@dataclass(frozen=True)
class Experiment:
    name: str
    saved_at: str
    accepted_frames: int
    simulated_landings: int
    matched: int
    calibration: str
    events: tuple[str, ...]
    measurements: tuple[Measurement, ...]

    def summarize(self) -> MassSummary:
        summary = MassSummary()
        for measurement in self.measurements:
            if measurement.mass is not None:
                summary.add(measurement.mass)
        return summary


def display_date(saved_at: str) -> str:
    return datetime.fromisoformat(saved_at).astimezone().strftime("%Y-%m-%d %H:%M %Z")


class ExperimentStore:
    def __init__(self, path: Path):
        self.path = path

    def _connect(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        return sqlite3.connect(self.path)

    def initialize(self):
        with closing(self._connect()) as db, db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS experiments (
                    id INTEGER PRIMARY KEY, name TEXT NOT NULL, saved_at TEXT NOT NULL,
                    accepted_frames INTEGER NOT NULL, simulated_landings INTEGER NOT NULL,
                    matched INTEGER NOT NULL, calibration TEXT NOT NULL, events TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS measurements (
                    experiment_id INTEGER NOT NULL REFERENCES experiments(id),
                    ordinal INTEGER NOT NULL, frame INTEGER NOT NULL,
                    x REAL NOT NULL, y REAL NOT NULL, contrast REAL NOT NULL, mass REAL,
                    PRIMARY KEY (experiment_id, ordinal)
                );
            """)

    def save(self, experiment: Experiment) -> int:
        with closing(self._connect()) as db, db:
            cursor = db.execute(
                """INSERT INTO experiments
                   (name, saved_at, accepted_frames, simulated_landings, matched, calibration, events)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    experiment.name, experiment.saved_at, experiment.accepted_frames,
                    experiment.simulated_landings, experiment.matched, experiment.calibration,
                    json.dumps(experiment.events),
                ),
            )
            experiment_id = cursor.lastrowid
            db.executemany(
                "INSERT INTO measurements VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    (experiment_id, index, point.frame, point.x, point.y, point.contrast, row.mass)
                    for index, row in enumerate(experiment.measurements)
                    for point in (row.observation,)
                ),
            )
        return experiment_id

    def list(self):
        with closing(self._connect()) as db:
            return db.execute("SELECT id, name, saved_at FROM experiments ORDER BY id DESC").fetchall()

    def load(self, experiment_id: int) -> Experiment:
        with closing(self._connect()) as db:
            row = db.execute(
                """SELECT name, saved_at, accepted_frames, simulated_landings, matched, calibration, events
                   FROM experiments WHERE id = ?""",
                (experiment_id,),
            ).fetchone()
            if row is None:
                raise ValueError("The selected experiment could not be found.")
            records = db.execute(
                "SELECT frame, x, y, contrast, mass FROM measurements WHERE experiment_id = ? ORDER BY ordinal",
                (experiment_id,),
            )
            measurements = tuple(
                Measurement(Observation(frame, x, y, contrast), mass)
                for frame, x, y, contrast, mass in records
            )
        return Experiment(*row[:-1], tuple(json.loads(row[-1])), measurements)


def write_csv(path: Path, measurements) -> None:
    with path.open("w", encoding="utf-8", newline="") as output:
        writer = csv.writer(output)
        writer.writerow(["frame", "x_normalized", "y_normalized", "contrast_adu", "estimated_mass_kda"])
        for row in measurements:
            point = row.observation
            writer.writerow([
                point.frame, point.x, point.y, round(point.contrast, 3),
                round(row.mass, 3) if row.mass is not None else "",
            ])


def write_report(path: Path, experiment: Experiment) -> None:
    summary = experiment.summarize()
    mean = f"{summary.mean:.1f} kDa" if summary.count else "Unavailable"
    sd = f"{summary.sample_stddev:.1f} kDa" if summary.count > 1 else "Unavailable"
    graph = "<p>Mass estimates are unavailable for this experiment.</p>"
    if summary.count:
        ceiling = max(summary.histogram)
        bars = []
        for index, count in enumerate(summary.histogram):
            height = round(150 * count / ceiling)
            bars.append(f'<rect x="{40 + index * 16}" y="{170 - height}" width="14" height="{height}"/>')
        ticks = "".join(
            f'<text x="{40 + mass * 16 // BIN_WIDTH_KDA}" y="190">{mass}</text>'
            for mass in range(0, len(summary.histogram) * BIN_WIDTH_KDA + 1, 80)
        )
        graph = (
            '<svg viewBox="0 0 575 220" role="img" aria-label="Mass histogram with ten kDa bins">'
            f'<g fill="#137b70">{"".join(bars)}</g>'
            '<path d="M40 20V170H552" stroke="#425166" fill="none"/>'
            f'<text x="33" y="24" text-anchor="end">{ceiling}</text>'
            f'<g text-anchor="middle" font-size="12">{ticks}<text x="296" y="213">Mass (kDa)</text></g></svg>'
        )
    events = "".join(f"<li>{escape(event)}</li>" for event in experiment.events)
    path.write_text(
        f"""<!doctype html><html lang="en"><meta charset="utf-8">
<title>{escape(experiment.name)} | MassScope</title>
<style>body{{font:16px system-ui;max-width:760px;margin:3rem auto;padding:0 1rem;color:#172335}}
dt{{font-weight:600}}dd{{margin:0 0 .65rem}}svg{{width:100%;max-width:575px}}</style>
<h1>{escape(experiment.name)}</h1>
<p>MassScope simulated experiment · {escape(display_date(experiment.saved_at))}</p>
<dl>
<dt>Accepted frames</dt><dd>{experiment.accepted_frames}</dd>
<dt>Camera detections</dt><dd>{len(experiment.measurements)}</dd>
<dt>Simulated landings matched</dt><dd>{experiment.matched} of {experiment.simulated_landings}</dd>
<dt>Calibrated estimates</dt><dd>{summary.count}</dd>
<dt>Mean estimated mass</dt><dd>{mean}</dd>
<dt>Sample standard deviation</dt><dd>{sd}</dd>
<dt>Calibration</dt><dd>{escape(experiment.calibration)}</dd>
</dl>
<h2>Estimated mass distribution</h2>{graph}
<h2>Recent diagnostics</h2>{f"<ul>{events}</ul>" if events else "<p>No diagnostic events recorded.</p>"}
<p>Synthetic measurements for demonstration only.</p></html>
""",
        encoding="utf-8",
    )
