/*
- LyricalWallpaper Controls Applet
- License: GPL-3.0-or-later
 */
import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as Controls
import QtCore
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasmoid
import org.kde.kirigami as Kirigami
import QtWebSockets

pragma ComponentBehavior: Bound

PlasmoidItem {
    id: root
    switchWidth: Kirigami.Units.gridUnit * 12
    switchHeight: Kirigami.Units.gridUnit * 12
    Plasmoid.backgroundHints: PlasmaCore.Types.DefaultBackground

    Settings {
        id: runtimeSettings
        location: StandardPaths.writableLocation(StandardPaths.RuntimeLocation) + "/lyricwall/runtime.ini"
        property string token: ""
        property int wsPort: 8765
    }

    property int wsPort: runtimeSettings.wsPort > 0 ? runtimeSettings.wsPort : 8765
    property string wsToken: runtimeSettings.token
    property bool wsConnected: false
    property bool isPlaying: false
    property bool daemonPaused: false
    property bool audioEnabled: false
    property string lyricMode: "synced"
    property real timePos: 0.0
    property real duration: 0.0
    property string mediaTitle: ""
    property string artist: ""
    property bool privacyMode: false
    property string scriptMode: "romanized"
    property var liveLines: []
    property int reconnectInterval: 1000

    toolTipMainText: root.privacyMode ? "LyricalWallpaper (Privacy Mode)" : (root.mediaTitle !== "" ? root.mediaTitle : "LyricalWallpaper")
    toolTipSubText: root.wsConnected ? (root.isPlaying ? "Playing" : "Paused / Ready") : "Daemon Offline"

    WebSocket {
        id: wsClient
        url: root.wsToken !== "" ? ("ws://127.0.0.1:" + root.wsPort + "/?token=" + root.wsToken) : ""
        active: root.wsToken !== ""
        onTextMessageReceived: function(message) {
            try {
                var data = JSON.parse(message)
                var st = data.status || data
                if (data.position_ms !== undefined) root.timePos = data.position_ms / 1000.0
                else if (st.time_pos !== undefined) root.timePos = st.time_pos
                if (data.duration_ms !== undefined) root.duration = data.duration_ms / 1000.0
                else if (st.duration !== undefined) root.duration = st.duration
                if (data.title !== undefined) root.mediaTitle = data.title
                else if (st.media_title !== undefined) root.mediaTitle = st.media_title
                if (data.artist !== undefined) root.artist = data.artist
                if (data.playing !== undefined) root.isPlaying = Boolean(data.playing)
                else if (st.state !== undefined) root.isPlaying = (st.state === "playing")
                if (data.paused !== undefined) root.daemonPaused = Boolean(data.paused)
                if (data.privacy_mode !== undefined) {
                    var prevPriv = root.privacyMode
                    root.privacyMode = Boolean(data.privacy_mode)
                    if (prevPriv && !root.privacyMode && data.position_ms !== undefined) {
                        root.timePos = data.position_ms / 1000.0
                    }
                }
                if (data.script_mode !== undefined) root.scriptMode = data.script_mode
                if (data.audio_enabled !== undefined) root.audioEnabled = Boolean(data.audio_enabled)
                if (data.lyric_mode !== undefined) root.lyricMode = data.lyric_mode
                if (data.lines !== undefined) root.liveLines = root.privacyMode ? [] : data.lines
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
            runtimeSettings.sync()
            wsClient.active = false
            if (root.wsToken !== "") wsClient.active = true
            root.reconnectInterval = Math.min(8000, root.reconnectInterval * 2)
        }
    }

    Timer {
        id: tokenPollTimer
        interval: 2000
        repeat: true
        running: !root.wsConnected
        onTriggered: {
            runtimeSettings.sync()
            if (root.wsToken !== "" && !wsClient.active) wsClient.active = true
        }
    }

    function sendCommand(cmdObj) {
        if (root.wsConnected) {
            cmdObj.type = "command"
            wsClient.sendTextMessage(JSON.stringify(cmdObj))
        }
    }

    function formatTime(secs) {
        var sTotal = Math.max(0, Math.floor(secs))
        var m = Math.floor(sTotal / 60)
        var s = sTotal % 60
        return m + ":" + (s < 10 ? "0" : "") + s
    }

    // Compact representation: adapts natively to KDE panel height and icon size
    compactRepresentation: MouseArea {
        id: compactRoot
        Layout.minimumWidth: height
        Layout.maximumWidth: height
        Layout.preferredWidth: height
        Layout.fillHeight: true
        hoverEnabled: true
        acceptedButtons: Qt.LeftButton | Qt.MiddleButton

        onClicked: function(mouse) {
            if (mouse.button === Qt.MiddleButton) {
                root.sendCommand({ "action": "toggle" })
            } else {
                root.expanded = !root.expanded
            }
        }

        Kirigami.Icon {
            anchors.centerIn: parent
            width: Math.min(parent.width, parent.height, Kirigami.Units.iconSizes.medium)
            height: width
            source: root.isPlaying ? "media-playback-start" : "applications-multimedia"
            active: compactRoot.containsMouse
        }

        Rectangle {
            visible: root.wsConnected && root.isPlaying
            width: 5
            height: 5
            radius: 2.5
            color: "#38bdf8"
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            anchors.margins: 3
        }
    }

    // Full representation: opens cleanly as a floating popup when clicked
    fullRepresentation: Item {
        Layout.preferredWidth: Kirigami.Units.gridUnit * 19
        Layout.preferredHeight: Kirigami.Units.gridUnit * 20
        Layout.minimumWidth: Kirigami.Units.gridUnit * 16
        Layout.minimumHeight: Kirigami.Units.gridUnit * 16

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: Kirigami.Units.smallSpacing * 2
            spacing: 8

            RowLayout {
                Layout.fillWidth: true
                spacing: 10

                Item {
                    id: cdDisc
                    Layout.preferredWidth: 40
                    Layout.preferredHeight: 40

                    Rectangle {
                        anchors.fill: parent
                        radius: width / 2
                        color: "#1e293b"
                        border.color: "#38bdf8"
                        border.width: 2

                        Rectangle {
                            anchors.centerIn: parent
                            width: 12
                            height: 12
                            radius: 6
                            color: "#0f172a"
                        }

                        RotationAnimator {
                            target: cdDisc
                            from: 0
                            to: 360
                            duration: 4000
                            running: root.expanded && root.wsConnected && root.isPlaying && !root.privacyMode
                            loops: Animation.Infinite
                        }
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2

                    Controls.Label {
                        Layout.fillWidth: true
                        text: root.privacyMode ? "[Protected Track]" : (root.mediaTitle !== "" ? root.mediaTitle : "No Media Playing")
                        font.bold: true
                        elide: Text.ElideRight
                    }

                    Controls.Label {
                        Layout.fillWidth: true
                        text: root.wsConnected ? (root.isPlaying ? "Playing" : "Paused / Ready") : "Offline"
                        opacity: 0.75
                        font.pixelSize: 11
                    }
                }
            }

            // Seek Bar
            RowLayout {
                Layout.fillWidth: true
                spacing: 8

                Controls.Label {
                    text: root.formatTime(root.timePos)
                    font.pixelSize: 10
                    opacity: 0.8
                }

                Controls.Slider {
                    id: seekBar
                    Layout.fillWidth: true
                    from: 0
                    to: root.duration > 0 ? root.duration : 100
                    value: root.timePos
                    onMoved: root.sendCommand({ "action": "seek", "seconds": value })
                }

                Controls.Label {
                    text: root.formatTime(root.duration)
                    font.pixelSize: 10
                    opacity: 0.8
                }
            }

            // Transport + Mode Controls
            RowLayout {
                Layout.alignment: Qt.AlignHCenter
                spacing: 6

                Controls.Button {
                    icon.name: "media-skip-backward"
                    onClicked: root.sendCommand({ "action": "prev" })
                }

                Controls.Button {
                    icon.name: root.isPlaying ? "media-playback-pause" : "media-playback-start"
                    onClicked: root.sendCommand({ "action": root.isPlaying ? "pause" : "play" })
                }

                Controls.Button {
                    icon.name: "media-skip-forward"
                    onClicked: root.sendCommand({ "action": "next" })
                }

                Controls.Button {
                    icon.name: root.audioEnabled ? "audio-volume-high" : "audio-volume-muted"
                    checkable: true
                    checked: root.audioEnabled
                    onClicked: root.sendCommand({ "action": "set_audio", "enabled": !root.audioEnabled })
                }

                Controls.Button {
                    text: root.scriptMode === "romanized" ? "Aa" : "अ"
                    onClicked: root.sendCommand({ "action": "script_mode", "mode": "toggle" })
                }

                Controls.Button {
                    icon.name: root.privacyMode ? "view-hidden" : "view-visible"
                    checkable: true
                    checked: root.privacyMode
                    onClicked: root.sendCommand({ "action": "privacy" })
                }
            }

            // Live Lyrics List
            ListView {
                cacheBuffer: 120
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                model: root.liveLines
                delegate: Rectangle {
                    required property var modelData
                    width: ListView.view ? ListView.view.width : 200
                    height: 26
                    color: mouseArea.containsMouse ? Qt.rgba(0.22, 0.74, 0.97, 0.16) : "transparent"
                    radius: 4

                    Controls.Label {
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.left: parent.left
                        anchors.leftMargin: 6
                        text: modelData.text || ""
                        font.pixelSize: 11
                        elide: Text.ElideRight
                        width: parent.width - 12
                    }

                    MouseArea {
                        id: mouseArea
                        anchors.fill: parent
                        hoverEnabled: true
                        onClicked: {
                            if (root.lyricMode === "synced" && !root.privacyMode && modelData.t !== undefined) {
                                root.sendCommand({ "action": "seek", "seconds": modelData.t })
                            }
                        }
                    }
                }
            }
        }
    }
}
