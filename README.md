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

1. Open **Overview** and select **Start acquisition**. The microscope panel streams synthetic grayscale camera frames, and teal rings mark detections from the image pixels. The feed footer compares those detections with known simulated landings using a three-pixel tolerance.
2. Select **Stop** to pause the simulation. Starting again continues the same session.
3. Open **Acquisition** for the feed or **Analysis** for a larger histogram.
4. While acquisition is paused, select **Calibration → Run reference calibration**. Six known reference masses are imaged and fitted to a linear contrast response. Calibration also applies to detections already in the session.
5. Select **Export live CSV** to save frame numbers, normalized detection coordinates, measured contrast in grayscale levels (ADU), and estimated mass in kDa. The mass field is blank before calibration and for estimates outside the 40–310 kDa reference range.

## Two-minute demo

1. In **Calibration**, run the reference calibration. Show the six reference measurements, the fitted equation, and the fit's R².
2. In **Diagnostics**, start the **80-frame sequence** and inject **Camera timeout**. Watch the fault and recovery messages, then wait for the sequence to finish.
3. In **Overview**, show the final camera frame and the particle matching counts. Open **Analysis** to inspect the estimated mass histogram and sample standard deviation.
4. In **Reports**, save the paused session as `Recovery demo`. Select that experiment, then export its CSV and HTML report. Open the HTML report in a browser to show the histogram, calibration details, and recovery log.

## Tests

Run the numerical, diagnostics, and storage regression tests from the repository root.

```sh
python -m unittest discover -s tests -v
```

With PySide6 installed, enable the offscreen Qt smoke test. It loads the same QML as the desktop application, runs acquisition through an injected fault, validates the frame feed, and exports a persisted report.

```sh
MASSSCOPE_TEST_QT=1 python -m unittest discover -s tests -v
```

GitHub Actions runs both test groups on Ubuntu for pushes and pull requests.

## Architecture and scope

The pure Python simulator generates reference landing events. A Qt controller advances it with a timer, exposes the application state to QML, and writes CSV exports. QML renders the feed, histogram, and workspace controls. The virtual camera renders each frame from the simulator's landing events. The detector finds bright local maxima and suppresses nearby duplicate peaks. The calibration converts image contrast to mass within the calibrated range. Analysis displays a histogram, mean, and sample standard deviation for those estimates.

On **Diagnostics**, run an 80-frame automated acquisition or inject a camera timeout, focus drift, or excessive noise during a run. The application checks for missing frames, measures background noise, and reads a reserved synthetic focus patch. Rejected frames do not contribute to detections, mass statistics, or the automated target. The application resets the simulated fault, waits two timer ticks, and checks the next frame before resuming. Three failed recovery attempts trigger a stop.

Open **Reports** while paused to save a named snapshot of the current experiment. Snapshots store measurements, accepted frame and matching counts, calibration details, and the recent diagnostic log in `experiments.sqlite3` under the user's Qt application data directory. Select a saved experiment to review its summary or export its CSV and a standalone HTML report with an embedded mass histogram. Saving a snapshot leaves the current session available for further acquisition.

Mass-population fitting remains a future milestone.
