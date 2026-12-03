import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Window {
    id: mainWindow
    width: 1280
    height: 800
    visible: true
    title: "LyricWall Desktop"
    color: "#0B0D12"

    property bool developerMode: backend ? backend.developerMode : false
    property bool privacyMode: false
    property string scriptMode: "romanized"
    property bool isPlaying: true
    property int activeIndex: 2
    property real currentPositionMs: 45000
    property real durationMs: 210000

    property var queueModel: [
        { index: 0, title: "Resonant Waves", artist: "Virtual Plain", duration_ms: 180000, lyric_mode: "synced" },
        { index: 1, title: "Patience is Creation", artist: "Ambient Dream", duration_ms: 220000, lyric_mode: "synced" },
        { index: 2, title: "Guiding Light", artist: "Harmonic Echo", duration_ms: 210000, lyric_mode: "synced" },
        { index: 3, title: "Seamless Transition", artist: "Future Void", duration_ms: 195000, lyric_mode: "plain" }
    ]

    property var lyricsModel: [
        { t: 10000, text: "Tracing footprints across digital sand." },
        { t: 25000, text: "Echoes of tomorrow whispering softly." },
        { t: 45000, text: "Resonant waves propagating across virtual plain." },
        { t: 65000, text: "Patience is creation in silent motion." },
        { t: 85000, text: "Guiding light through code and harmony." }
    ]

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        // Header Bar
        Rectangle {
            Layout.fillWidth: true
            height: 64
            color: "#141822"
            border.color: "#1e293b"
            border.width: 1

            RowLayout {
                anchors.fill: parent
                anchors.margins: 16
                spacing: 16

                Row {
                    spacing: 12
                    Rectangle {
                        width: 36; height: 36; radius: 8
                        color: "#38bdf8"
                        Text { anchors.centerIn: parent; text: "LW"; font.bold: true; color: "#0f172a"; font.pixelSize: 16 }
                    }
                    Text { text: "LyricWall"; color: "#f8fafc"; font.bold: true; font.pixelSize: 20; font.family: "Inter" }
                    Rectangle {
                        width: 80; height: 24; radius: 12
                        color: "#065f46"
                        Text { anchors.centerIn: parent; text: "Connected"; color: "#34d399"; font.pixelSize: 12 }
                    }
                }

                Item { Layout.fillWidth: true }

                Row {
                    spacing: 16

                    // Privacy Toggle
                    Button {
                        text: privacyMode ? "Privacy: ON" : "Privacy: OFF"
                        onClicked: privacyMode = !privacyMode
                    }

                    // Script Mode Toggle
                    Button {
                        text: scriptMode === "romanized" ? "Script: Rom" : "Script: Orig"
                        onClicked: scriptMode = (scriptMode === "romanized" ? "original" : "romanized")
                    }

                    // Developer Mode Switch
                    Row {
                        spacing: 8
                        Text { text: "Developer Mode"; color: "#cbd5e1"; font.pixelSize: 14; anchors.verticalCenter: parent.verticalCenter }
                        Switch {
                            checked: developerMode
                            onToggled: {
                                developerMode = checked
                                if (backend) backend.setDeveloperMode(checked)
                            }
                        }
                    }
                }
            }
        }

        // Main Body (38% / 62% Split)
        SplitView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            orientation: Qt.Horizontal

            // Left Column (38%)
            Rectangle {
                SplitView.preferredWidth: parent.width * 0.38
                SplitView.minimumWidth: 320
                color: "#0f172a"

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 16
                    spacing: 16

                    Text { text: "Playlist & Queue"; color: "#f8fafc"; font.bold: true; font.pixelSize: 18 }

                    RowLayout {
                        Layout.fillWidth: true
                        TextField {
                            id: urlInput
                            Layout.fillWidth: true
                            placeholderText: "Enter YouTube URL or Playlist..."
                        }
                        Button {
                            text: "Load"
                            onClicked: {
                                if (backend && urlInput.text) {
                                    backend.runCliCommand("start " + urlInput.text)
                                }
                            }
                        }
                    }

                    ListView {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        model: queueModel
                        delegate: Rectangle {
                            width: parent.width
                            height: 56
                            color: index === activeIndex ? "#1e293b" : "transparent"
                            radius: 8
                            border.color: index === activeIndex ? "#38bdf8" : "transparent"
                            border.width: 1

                            RowLayout {
                                anchors.fill: parent
                                anchors.margins: 12
                                Column {
                                    Layout.fillWidth: true
                                    Text { text: modelData.title; color: "#f8fafc"; font.bold: true; font.pixelSize: 14 }
                                    Text { text: modelData.artist; color: "#94a3b8"; font.pixelSize: 12 }
                                }
                                Rectangle {
                                    width: 50; height: 22; radius: 11
                                    color: modelData.lyric_mode === "synced" ? "#0284c7" : "#334155"
                                    Text { anchors.centerIn: parent; text: modelData.lyric_mode; color: "#ffffff"; font.pixelSize: 10 }
                                }
                            }
                            MouseArea {
                                anchors.fill: parent
                                onClicked: activeIndex = modelData.index
                            }
                        }
                    }
                }
            }

            // Right Column (62%)
            Rectangle {
                SplitView.fillWidth: true
                color: "#0B0D12"

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 24
                    spacing: 20

                    // Now Playing Header & Vinyl
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 20

                        Rectangle {
                            width: 80; height: 80; radius: 40
                            color: "#1e293b"
                            border.color: "#38bdf8"
                            border.width: 2
                            RotationAnimation on rotation {
                                running: isPlaying
                                from: 0; to: 360
                                duration: 5000
                                loops: Animation.Infinite
                            }
                            Rectangle { anchors.centerIn: parent; width: 24; height: 24; radius: 12; color: "#0B0D12" }
                        }

                        Column {
                            Layout.fillWidth: true
                            spacing: 4
                            Text { text: privacyMode ? "[Redacted Title]" : queueModel[activeIndex].title; color: "#f8fafc"; font.bold: true; font.pixelSize: 24 }
                            Text { text: privacyMode ? "[Redacted Artist]" : queueModel[activeIndex].artist; color: "#94a3b8"; font.pixelSize: 16 }
                        }
                    }

                    // Synced Lyrics Stage
                    Rectangle {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        color: "#141822"
                        radius: 12
                        border.color: "#1e293b"
                        border.width: 1

                        ListView {
                            id: lyricsList
                            anchors.fill: parent
                            anchors.margins: 20
                            model: lyricsModel
                            delegate: Item {
                                width: parent.width
                                height: 50
                                Text {
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: modelData.text
                                    color: index === 2 ? "#38bdf8" : "#64748b"
                                    font.bold: index === 2
                                    font.pixelSize: index === 2 ? 28 : 18
                                    font.family: "Inter"
                                }
                                MouseArea {
                                    anchors.fill: parent
                                    onClicked: currentPositionMs = modelData.t
                                }
                            }
                        }
                    }

                    // Transport Bar & Seek Slider
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 8

                        RowLayout {
                            Layout.fillWidth: true
                            Text { text: "00:45"; color: "#94a3b8"; font.pixelSize: 12 }
                            Slider {
                                Layout.fillWidth: true
                                value: currentPositionMs / durationMs
                                onMoved: currentPositionMs = value * durationMs
                            }
                            Text { text: "03:30"; color: "#94a3b8"; font.pixelSize: 12 }
                        }

                        RowLayout {
                            Layout.alignment: Qt.AlignHCenter
                            spacing: 24
                            Button { text: "⏮ Prev"; onClicked: if (activeIndex > 0) activeIndex-- }
                            Button { text: isPlaying ? "⏸ Pause" : "▶ Play"; onClicked: isPlaying = !isPlaying }
                            Button { text: "⏭ Next"; onClicked: if (activeIndex < queueModel.length - 1) activeIndex++ }
                        }
                    }

                    // Developer Mode Drawer (Collapsible)
                    Rectangle {
                        Layout.fillWidth: true
                        height: developerMode ? 180 : 0
                        visible: developerMode
                        color: "#1e293b"
                        radius: 12
                        clip: true

                        Behavior on height { NumberAnimation { duration: 250 } }

                        ColumnLayout {
                            anchors.fill: parent
                            anchors.margins: 16
                            spacing: 12

                            Text { text: "Developer Mode Control Panel"; color: "#38bdf8"; font.bold: true; font.pixelSize: 16 }

                            GridLayout {
                                columns: 2
                                Layout.fillWidth: true
                                spacing: 12

                                Button {
                                    text: "Run Doctor Diagnostics"
                                    onClicked: {
                                        if (backend) {
                                            var res = backend.runCliCommand("doctor")
                                            console.log(res)
                                        }
                                    }
                                }
                                Button {
                                    text: "Open Visual Mask Editor"
                                    onClicked: {
                                        if (backend) backend.runCliCommand("mask-edit")
                                    }
                                }
                                Button {
                                    text: "Resolve All Queue Lyrics"
                                    onClicked: {
                                        if (backend) backend.runCliCommand("resolve-all https://youtube.com/watch?v=mock")
                                    }
                                }
                                Button {
                                    text: "Select Mask Profile"
                                    onClicked: {
                                        if (backend) backend.runCliCommand("mask-select /tmp/test.jpg --profile examples/default_wall_profile.json")
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
