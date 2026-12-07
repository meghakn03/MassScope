# MassScope Studio

MassScope is a native desktop proof of concept for a mass photometry workflow. It uses synthetic particle landings and runs without an instrument. The simulated mass values and graphical feed are illustrative and have no scientific validation.

## Run locally

From the repository root, use Python 3.9–3.13 and a virtual environment. The application uses the PySide6 Essentials distribution, which includes the Qt Quick modules used by the studio. See the [Qt for Python 6.8 setup guide](https://doc.qt.io/qtforpython-6.8/gettingstarted.html) for platform requirements.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m massscope
```

On Windows, activate the environment with `.venv\Scripts\Activate.ps1` in PowerShell.

## Desktop walkthrough

1. Open **Overview** and select **Start acquisition**. The microscope panel plots generated landing positions, and the histogram and counters update as events arrive.
2. Select **Stop** to pause the simulation. Starting again continues the same session.
3. Open **Acquisition** for the feed or **Analysis** for a larger histogram.
4. Select **Export CSV** to save the session's particle records. Each row contains a simulated frame number, normalized landing coordinates, and a synthetic particle mass in kDa.

## Architecture and scope

The pure Python simulator generates landing events and aggregates the mass distribution. A Qt controller advances it with a timer, exposes the application state to QML, and writes CSV exports. QML renders the feed, histogram, and workspace controls. The virtual camera renders each frame from the simulator's landing events. The live histogram and CSV export currently use those ground-truth events. Image-based particle detection is the next milestone.

The Calibration and Diagnostics pages are placeholders. Reference fitting, fault simulation and recovery, automated sequences, persistent experiment storage, and scientific reports are future milestones. Reports currently provides access to the CSV export workflow.
