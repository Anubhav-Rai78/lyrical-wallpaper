/*
 * LyricWall Controls Applet (Phase 7).
 * License: GPL-3.0-or-later
 */
import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as Controls
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasmoid
import QtWebSockets

pragma ComponentBehavior: Bound

PlasmoidItem {
    id: root
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground

    property int wsPort: 8765
    property string wsToken: ""
    property bool wsConnected: false
    property bool isPlaying: false
    property bool daemonPaused: false
    property string lyricMode: "synced"
    property real timePos: 0.0
    property real duration: 0.0
    property string mediaTitle: ""
    property string filename: ""
    property bool privacyMode: false
    property string scriptMode: "romanized"
    property int reconnectInterval: 1000

    WebSocket {
        id: wsClient
        url: "ws://127.0.0.1:" + root.wsPort + "/?token=" + root.wsToken
        active: true
        onTextMessageReceived: function(message) {
            try {
                var data = JSON.parse(message)
                var st = data.status || data
                if (st.time_pos !== undefined) root.timePos = st.time_pos
                if (st.duration !== undefined) root.duration = st.duration
                if (st.media_title !== undefined) root.mediaTitle = st.media_title
                if (st.filename !== undefined) root.filename = st.filename
                if (st.state !== undefined) {
                    root.isPlaying = (st.state === "playing")
                    root.daemonPaused = (st.state === "paused")
                }
                if (st.paused !== undefined) root.daemonPaused = st.paused
                if (data.script_mode !== undefined) root.scriptMode = data.script_mode
                root.wsConnected = true
                root.reconnectInterval = 1000
            } catch (e) {}
        }
        onStatusChanged: {
            if (status === WebSocket.Error || status === WebSocket.Closed) {
                root.wsConnected = false
                reconnectTimer.restart()
            } else if (status === WebSocket.Open) {
                root.wsConnected = true
                root.reconnectInterval = 1000
            }
        }
    }

    Timer {
        id: reconnectTimer
        interval: root.reconnectInterval
        running: false
        repeat: false
        onTriggered: {
            wsClient.active = false
            wsClient.active = true
            root.reconnectInterval = Math.min(15000, root.reconnectInterval * 2)
        }
    }

    function sendCommand(cmdObj) {
        if (root.wsConnected) {
            wsClient.sendTextMessage(JSON.stringify(cmdObj))
        }
    }

    function formatTime(secs) {
        var m = Math.floor(secs / 60)
        var s = Math.floor(secs % 60)
        return m + ":" + (s < 10 ? "0" : "") + s
    }

    readonly property var sampleLyrics: [
        { time_ms: 0, text: "System boot and initialization." },
        { time_ms: 5000, text: "Daemon listening on secure runtime socket." },
        { time_ms: 12000, text: "Neon pulse echoing through glass window." },
        { time_ms: 20000, text: "LyricWall Stream frequency modulation." },
        { time_ms: 30000, text: "Harmonizing digital flows across workspace." }
    ]

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 10
        spacing: 8

        RowLayout {
            Layout.fillWidth: true
            spacing: 10

            // Rotating CD Disc
            Item {
                id: cdDisc
                Layout.preferredWidth: 48
                Layout.preferredHeight: 48

                Rectangle {
                    anchors.fill: parent
                    radius: width / 2
                    color: "#1e293b"
                    border.color: "#38bdf8"
                    border.width: 2

                    Rectangle {
                        anchors.centerIn: parent
                        width: 14
                        height: 14
                        radius: 7
                        color: "#0f172a"
                    }

                    RotationAnimator {
                        target: cdDisc
                        from: 0
                        to: 360
                        duration: 4000
                        running: root.wsConnected && root.isPlaying && !root.privacyMode
                        loops: Animation.Infinite
                    }
                }
            }

            ColumnLayout {
                Layout.fillWidth: true
                spacing: 2

                Text {
                    Layout.fillWidth: true
                    text: root.privacyMode ? "[Protected Track]" : (root.mediaTitle !== "" ? root.mediaTitle : "No Media Playing")
                    color: "#f8fafc"
                    font.bold: true
                    font.pixelSize: 13
                    elide: Text.ElideRight
                }

                Text {
                    Layout.fillWidth: true
                    text: root.wsConnected ? (root.isPlaying ? "Playing" : "Paused / Ready") : "Offline (Daemon Stopped)"
                    color: root.wsConnected ? "#38bdf8" : "#ef4444"
                    font.pixelSize: 11
                }
            }

            RowLayout {
                spacing: 4

                Controls.Button {
                    text: root.scriptMode === "romanized" ? "Aa" : "अ"
                    onClicked: {
                        root.scriptMode = (root.scriptMode === "romanized" ? "original" : "romanized")
                        root.sendCommand({ "action": "script_mode", "mode": root.scriptMode })
                    }
                }

                Controls.Button {
                    text: root.privacyMode ? "👁 Off" : "👁 On"
                    onClicked: {
                        root.privacyMode = !root.privacyMode
                        root.sendCommand({ "action": "privacy", "privacy": root.privacyMode })
                    }
                }
            }
        }

        // Seek Bar
        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            Text {
                text: root.formatTime(root.timePos)
                color: "#94a3b8"
                font.pixelSize: 10
            }

            Controls.Slider {
                id: seekBar
                Layout.fillWidth: true
                from: 0
                to: root.duration > 0 ? root.duration : 100
                value: root.timePos
                onMoved: {
                    root.sendCommand({ "action": "seek", "position": value })
                }
            }

            Text {
                text: root.formatTime(root.duration)
                color: "#94a3b8"
                font.pixelSize: 10
            }
        }

        // Playback buttons
        RowLayout {
            Layout.alignment: Qt.AlignHCenter
            spacing: 12

            Controls.Button {
                text: "⏮ Prev"
                onClicked: root.sendCommand({ "action": "prev" })
            }

            Controls.Button {
                text: root.isPlaying ? "⏸ Pause" : "▶ Play"
                onClicked: root.sendCommand({ "action": root.isPlaying ? "pause" : "play" })
            }

            Controls.Button {
                text: "⏭ Next"
                onClicked: root.sendCommand({ "action": "next" })
            }
        }

        // Synced / Plain Lyrics List
        ListView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            model: root.sampleLyrics
            delegate: Rectangle {
                required property var modelData
                width: parent ? parent.width : 200
                height: 28
                color: mouseArea.containsMouse ? "#334155" : "transparent"
                radius: 4

                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.left: parent.left
                    anchors.leftMargin: 6
                    text: modelData.text
                    color: root.privacyMode ? "#64748b" : "#f1f5f9"
                    font.pixelSize: 11
                    elide: Text.ElideRight
                    width: parent.width - 12
                }

                MouseArea {
                    id: mouseArea
                    anchors.fill: parent
                    hoverEnabled: true
                    onClicked: {
                        if (root.lyricMode === "synced" && !root.privacyMode) {
                            root.sendCommand({ "action": "seek", "position_ms": modelData.time_ms })
                        }
                    }
                }
            }
        }
    }
}
