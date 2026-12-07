import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts

ApplicationWindow {
    id: studio
    required property QtObject acquisition
    property int section: 0
    property string exportStatus: ""
    readonly property string ink: "#edf3fc"
    readonly property string muted: "#a4b5cc"
    readonly property string accent: "#66e5cc"
    readonly property string panel: "#172335"
    readonly property string outline: "#293a50"
    readonly property var sections: ["Overview", "Acquisition", "Calibration", "Analysis", "Diagnostics", "Reports"]

    title: "MassScope Studio"
    width: 1140
    height: 740
    minimumWidth: 850
    minimumHeight: 630
    visible: true
    color: "#101a29"

    component Caption: Label {
        color: studio.muted
        font.pixelSize: 13
    }

    component Heading: Label {
        color: studio.ink
        font.pixelSize: 19
        font.bold: true
    }

    component Panel: Rectangle {
        color: studio.panel
        border.color: studio.outline
        radius: 12
    }

    component Metric: Panel {
        id: metric
        property string name
        property string value
        Layout.fillWidth: true
        implicitHeight: 94

        Column {
            anchors.left: parent.left
            anchors.leftMargin: 18
            anchors.verticalCenter: parent.verticalCenter
            spacing: 7

            Caption { text: metric.name }
            Heading { text: metric.value; font.pixelSize: 26 }
        }
    }

    component Action: Button {
        id: action
        property bool primary: false
        leftPadding: 15
        rightPadding: 15
        topPadding: 10
        bottomPadding: 10
        contentItem: Label {
            text: action.text
            color: action.primary && action.enabled ? "#102a2a" : studio.ink
            opacity: action.enabled ? 1 : 0.45
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
            font.bold: action.primary
        }
        background: Rectangle {
            radius: 7
            color: action.primary && action.enabled ? studio.accent : action.hovered ? "#293c54" : studio.panel
            border.color: action.activeFocus ? studio.accent : studio.outline
        }
    }

    FileDialog {
        id: exportDialog
        title: "Export synthetic measurements"
        fileMode: FileDialog.SaveFile
        nameFilters: ["CSV files (*.csv)"]
        defaultSuffix: "csv"
        onAccepted: studio.acquisition.exportCsv(selectedFile)
    }

    FileDialog {
        id: savedCsvDialog
        title: "Export saved experiment measurements"
        fileMode: FileDialog.SaveFile
        nameFilters: ["CSV files (*.csv)"]
        defaultSuffix: "csv"
        onAccepted: studio.acquisition.exportSavedCsv(selectedFile)
    }

    FileDialog {
        id: reportDialog
        title: "Export experiment report"
        fileMode: FileDialog.SaveFile
        nameFilters: ["HTML files (*.html)"]
        defaultSuffix: "html"
        onAccepted: studio.acquisition.exportReport(selectedFile)
    }

    Connections {
        target: studio.acquisition
        function onExportFinished(message) { studio.exportStatus = message }
    }

    RowLayout {
        anchors.fill: parent
        spacing: 0

        Rectangle {
            Layout.fillHeight: true
            Layout.preferredWidth: 172
            color: "#131e2e"

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 15
                spacing: 7

                Heading {
                    text: "MassScope"
                    font.pixelSize: 22
                    Layout.topMargin: 7
                }
                Caption { text: "Instrument Studio" }
                Caption {
                    text: "WORKSPACE"
                    font.pixelSize: 11
                    font.letterSpacing: 1.5
                    Layout.topMargin: 27
                    Layout.bottomMargin: 4
                }
                Repeater {
                    model: studio.sections
                    delegate: Action {
                        required property string modelData
                        required property int index
                        Layout.fillWidth: true
                        text: modelData
                        primary: studio.section === index
                        onClicked: studio.section = index
                    }
                }
                Item { Layout.fillHeight: true }
                Caption { text: "●  Simulator connected"; color: studio.accent }
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.margins: 22
            spacing: 14

            RowLayout {
                Layout.fillWidth: true

                ColumnLayout {
                    spacing: 4
                    Heading { text: studio.sections[studio.section]; font.pixelSize: 28 }
                    Caption { text: "Mass photometry simulator · Synthetic data" }
                }
                Item { Layout.fillWidth: true }
                Caption {
                    text: studio.acquisition.running ? "●  Acquiring" : "○  Idle"
                    color: studio.acquisition.running ? studio.accent : studio.muted
                }
            }

            RowLayout {
                visible: studio.section === 0 || studio.section === 1 || studio.section === 3
                Layout.fillWidth: true
                spacing: 12
                Metric {
                    name: "Detected particles"
                    value: Number(studio.acquisition.detected).toLocaleString(Qt.locale(), "f", 0)
                }
                Metric {
                    name: "Mean estimated mass"
                    value: studio.acquisition.estimatedCount ? studio.acquisition.meanMass.toFixed(1) + " kDa" : "—"
                }
                Metric { name: "Frame"; value: String(studio.acquisition.frame) }
            }

            RowLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                spacing: 12
                visible: studio.section === 0 || studio.section === 1 || studio.section === 3

                Panel {
                    visible: studio.section !== 3
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.preferredWidth: 1

                    ColumnLayout {
                        anchors.fill: parent
                        anchors.margins: 14
                        spacing: 10

                        Heading { text: "Simulated microscope feed"; font.pixelSize: 16 }
                        Rectangle {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            radius: 6
                            color: "#0b1423"
                            clip: true

                            Image {
                                id: cameraView
                                anchors.fill: parent
                                source: "image://camera/frame/" + studio.acquisition.frame
                                fillMode: Image.PreserveAspectFit
                                cache: false

                                Repeater {
                                    model: studio.acquisition.markers
                                    delegate: Rectangle {
                                        required property var modelData
                                        width: 13
                                        height: 13
                                        radius: width / 2
                                        color: "transparent"
                                        border.color: studio.accent
                                        border.width: 2
                                        x: (cameraView.width - cameraView.paintedWidth) / 2
                                           + modelData.x * cameraView.paintedWidth - width / 2
                                        y: (cameraView.height - cameraView.paintedHeight) / 2
                                           + modelData.y * cameraView.paintedHeight - height / 2
                                    }
                                }
                            }
                            Caption {
                                anchors.centerIn: parent
                                visible: studio.acquisition.frame === 0
                                text: "Start acquisition to stream camera frames"
                                width: parent.width - 24
                                horizontalAlignment: Text.AlignHCenter
                                wrapMode: Text.WordWrap
                                color: "#ffffff"
                                background: Rectangle { color: "#cc101a29"; radius: 4 }
                            }
                        }
                        Caption {
                            text: studio.acquisition.running ? "●  Live · Simulated grayscale camera"
                                  : studio.acquisition.frame > 0 ? "Paused · Last captured frame"
                                  : "Idle · Simulated grayscale camera"
                        }
                        Caption {
                            Layout.fillWidth: true
                            wrapMode: Text.WordWrap
                            text: studio.acquisition.matched + " / " + studio.acquisition.count
                                  + " simulated landings matched · "
                                  + (studio.acquisition.detected - studio.acquisition.matched)
                                  + " unmatched detections"
                        }
                    }
                }

                Panel {
                    visible: studio.section !== 1
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.preferredWidth: 1

                    ColumnLayout {
                        anchors.fill: parent
                        anchors.margins: 14
                        spacing: 10

                        Heading { text: "Estimated mass distribution"; font.pixelSize: 16 }
                        Caption {
                            Layout.fillWidth: true
                            wrapMode: Text.WordWrap
                            text: studio.acquisition.estimatedCount + " estimates · "
                                  + (studio.acquisition.detected - studio.acquisition.estimatedCount)
                                  + " without a mass estimate"
                                  + (studio.acquisition.estimatedCount > 1
                                     ? " · SD " + studio.acquisition.massStddev.toFixed(1) + " kDa" : "")
                        }
                        Canvas {
                            id: histogramCanvas
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            onWidthChanged: requestPaint()
                            onHeightChanged: requestPaint()

                            Connections {
                                target: studio.acquisition
                                function onChanged() { histogramCanvas.requestPaint() }
                            }

                            onPaint: {
                                const ctx = getContext("2d")
                                const bins = studio.acquisition.histogram
                                const maximum = Math.max(4, Math.ceil(Math.max.apply(null, bins) / 4) * 4)
                                const left = 38
                                const top = 14
                                const plotWidth = Math.max(1, width - left - 20)
                                const plotHeight = Math.max(1, height - top - 25)
                                const barWidth = plotWidth / bins.length

                                ctx.clearRect(0, 0, width, height)
                                ctx.font = "11px sans-serif"
                                ctx.textAlign = "right"
                                for (let tick = 0; tick <= 4; tick++) {
                                    const y = top + plotHeight * (1 - tick / 4)
                                    ctx.fillStyle = studio.outline
                                    ctx.fillRect(left, y, plotWidth, 1)
                                    ctx.fillStyle = studio.muted
                                    ctx.fillText(String(maximum * tick / 4), left - 5, y + 4)
                                }
                                ctx.fillStyle = studio.accent
                                for (let index = 0; index < bins.length; index++) {
                                    const barHeight = plotHeight * bins[index] / maximum
                                    ctx.fillRect(left + index * barWidth, top + plotHeight - barHeight,
                                                 Math.max(1, barWidth - 1), barHeight)
                                }
                                ctx.fillStyle = studio.muted
                                ctx.textAlign = "center"
                                for (let mass = 0; mass <= 320; mass += 80)
                                    ctx.fillText(String(mass), left + plotWidth * mass / 320, height - 6)
                            }
                        }
                        Caption { text: "Particle mass (kDa)"; Layout.alignment: Qt.AlignHCenter }
                    }
                }
            }

            Panel {
                visible: studio.section === 2 || studio.section === 4 || studio.section === 5
                Layout.fillWidth: true
                Layout.fillHeight: true

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 20
                    spacing: 10

                    Heading {
                        text: studio.section === 2 ? "Reference calibration"
                              : studio.section === 4 ? "Instrument diagnostics" : "Experiment archive"
                    }
                    Caption {
                        Layout.fillWidth: true
                        wrapMode: Text.WordWrap
                        text: studio.section === 2 ? studio.acquisition.calibrationStatus
                              : studio.section === 4 ? studio.acquisition.diagnosticsStatus
                              : studio.acquisition.storageStatus || "Save the paused session or open a saved experiment."
                    }
                    Action {
                        visible: studio.section === 2
                        text: "Run reference calibration"
                        enabled: !studio.acquisition.running
                        onClicked: studio.acquisition.runCalibration()
                    }
                    Caption {
                        visible: studio.section === 2
                        text: "Reference mass (kDa)   /   Mean contrast (ADU)"
                    }
                    Repeater {
                        model: studio.section === 2 ? studio.acquisition.references : []
                        delegate: Caption {
                            required property var modelData
                            text: modelData.mass + " kDa   /   " + modelData.contrast.toFixed(2) + " ADU"
                        }
                    }
                    Action {
                        visible: studio.section === 4
                        enabled: !studio.acquisition.running
                        text: "Run 80-frame sequence"
                        onClicked: studio.acquisition.runSequence()
                    }
                    Flow {
                        Layout.fillWidth: true
                        implicitHeight: childrenRect.height
                        spacing: 8
                        visible: studio.section === 4

                        Repeater {
                            model: ["Camera timeout", "Focus drift", "Excessive signal noise"]
                            delegate: Action {
                                required property string modelData
                                text: modelData
                                enabled: studio.acquisition.running && studio.acquisition.canInjectFault
                                onClicked: studio.acquisition.injectFault(modelData)
                            }
                        }
                    }
                    ListView {
                        id: eventLog
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        visible: studio.section === 4
                        clip: true
                        spacing: 8
                        model: studio.acquisition.diagnosticEvents
                        delegate: Caption {
                            required property string modelData
                            width: eventLog.width
                            text: modelData
                            wrapMode: Text.WordWrap
                        }
                        ScrollBar.vertical: ScrollBar {}
                    }
                    RowLayout {
                        visible: studio.section === 5
                        Layout.fillWidth: true

                        TextField {
                            id: experimentName
                            Layout.fillWidth: true
                            placeholderText: "Experiment name"
                            maximumLength: 120
                            Accessible.name: "Experiment name"
                        }
                        Action {
                            text: "Save experiment"
                            enabled: !studio.acquisition.running && studio.acquisition.acceptedFrames > 0
                                     && experimentName.text.trim().length > 0
                            onClicked: studio.acquisition.saveExperiment(experimentName.text)
                        }
                    }
                    ComboBox {
                        id: experimentPicker
                        visible: studio.section === 5
                        Layout.fillWidth: true
                        model: studio.acquisition.experiments
                        textRole: "label"
                        valueRole: "experimentId"
                        displayText: count ? currentText : "No saved experiments"
                        Accessible.name: "Saved experiments"
                        onCurrentValueChanged: studio.acquisition.selectExperiment(currentValue || 0)
                    }
                    Caption {
                        visible: studio.section === 5 && studio.acquisition.hasSelectedExperiment
                        Layout.fillWidth: true
                        wrapMode: Text.WordWrap
                        text: studio.acquisition.selectedSummary
                    }
                    RowLayout {
                        visible: studio.section === 5
                        Action {
                            text: "Export saved CSV"
                            enabled: studio.acquisition.hasSelectedExperiment
                            onClicked: savedCsvDialog.open()
                        }
                        Action {
                            text: "Export HTML report"
                            enabled: studio.acquisition.hasSelectedExperiment
                            onClicked: reportDialog.open()
                        }
                    }
                    Item { Layout.fillHeight: true; visible: studio.section !== 4 }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 8

                Action {
                    text: "▶  Start acquisition"
                    primary: true
                    enabled: !studio.acquisition.running
                    onClicked: studio.acquisition.start()
                }
                Action {
                    text: "■  Stop"
                    enabled: studio.acquisition.running
                    onClicked: studio.acquisition.stop()
                }
                Item { Layout.fillWidth: true }
                Action {
                    text: "Export live CSV"
                    enabled: studio.acquisition.detected > 0
                    onClicked: exportDialog.open()
                }
            }
            Caption {
                Layout.fillWidth: true
                elide: Text.ElideRight
                text: studio.exportStatus || "Synthetic measurements for demonstration only"
            }
        }
    }
}
