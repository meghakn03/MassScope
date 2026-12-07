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

1. Open **Overview** and select **Start acquisition**. The microscope panel plots generated landing positions, and teal rings mark detections from the image pixels. The feed footer compares those detections with known simulated landings using a three-pixel tolerance.
2. Select **Stop** to pause the simulation. Starting again continues the same session.
3. Open **Acquisition** for the feed or **Analysis** for a larger histogram.
4. Select **Export CSV** to save the session's simulated reference landings. Each row contains a simulated frame number, normalized landing coordinates, and a synthetic particle mass in kDa.

## Architecture and scope

The pure Python simulator generates landing events and aggregates the mass distribution. A Qt controller advances it with a timer, exposes the application state to QML, and writes CSV exports. QML renders the feed, histogram, and workspace controls. The virtual camera renders each frame from the simulator's landing events. The detector finds bright local maxima and suppresses nearby duplicate peaks. The histogram, mean mass, and CSV export use simulated reference masses. Estimating mass from image contrast requires the calibration milestone.

The Calibration and Diagnostics pages are placeholders. Reference fitting, fault simulation and recovery, automated sequences, persistent experiment storage, and scientific reports are future milestones. Reports currently provides access to the CSV export workflow.
