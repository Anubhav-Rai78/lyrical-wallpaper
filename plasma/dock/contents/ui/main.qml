import QtQuick
import QtQuick.Controls as QQC2
import QtCore
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.ksysguard.sensors as Sensors
import QtWebSockets

PlasmoidItem {
    id: dockRoot

    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground
    Plasmoid.status: noteInput.activeFocus ? PlasmaCore.Types.AcceptingInputStatus : PlasmaCore.Types.ActiveStatus

    implicitWidth: 132
    implicitHeight: 920

    property bool wsConnected: false
    property bool isPlaying: false
    property bool daemonPaused: false
    property real playbackTime: 0.0
    property real trackDuration: 0.0
    property int pomoSeconds: 25 * 60
    property bool pomoRunning: false
    property double lastCommandEpoch: 0
    property double lastRemoteStateEpoch: 0

    // Native KDE Plasma 6 KSystemStats sensors (CPU & RAM only, zero shell overhead)
    Sensors.Sensor {
        id: cpuSensor
        sensorId: "cpu/all/usage"
        updateRateLimit: 1500
    }

    Sensors.Sensor {
        id: ramSensor
        sensorId: "memory/physical/usedPercent"
        updateRateLimit: 1500
    }

    readonly property int cpuPct: Math.max(0, Math.min(100, Math.round(Number(cpuSensor.value) || 0)))
    readonly property int ramPct: Math.max(0, Math.min(100, Math.round(Number(ramSensor.value) || 0)))

    Settings {
        id: runtimeSettings
        location: StandardPaths.writableLocation(StandardPaths.RuntimeLocation) + "/lyricwall/runtime.ini"
        property string token: ""
        property int wsPort: 8765
    }

    Settings {
        id: noteStorage
        category: "LyricWallStickyNote"
        property string noteText: ""
    }

    WebSocket {
        id: wsClient
        url: runtimeSettings.token !== "" ? ("ws://127.0.0.1:" + (runtimeSettings.wsPort || 8765) + "/?token=" + runtimeSettings.token) : ""
        active: runtimeSettings.token !== ""
        onTextMessageReceived: function(message) {
            try {
                var data = JSON.parse(message)
                var st = data.status || data
                var prevPlay = dockRoot.isPlaying
                var prevPause = dockRoot.daemonPaused

                if (data.playing !== undefined) dockRoot.isPlaying = Boolean(data.playing)
                else if (st.state !== undefined) dockRoot.isPlaying = (st.state === "playing")

                if (data.paused !== undefined) dockRoot.daemonPaused = Boolean(data.paused)
                else if (st.paused !== undefined) dockRoot.daemonPaused = Boolean(st.paused)

                if (prevPlay !== dockRoot.isPlaying || prevPause !== dockRoot.daemonPaused) {
                    dockRoot.lastRemoteStateEpoch = Date.now()
                }

                if (data.position_ms !== undefined) dockRoot.playbackTime = Number(data.position_ms) / 1000.0
                else if (st.time_pos !== undefined) dockRoot.playbackTime = Number(st.time_pos)

                if (data.duration_ms !== undefined) dockRoot.trackDuration = Number(data.duration_ms) / 1000.0
                else if (st.duration !== undefined) dockRoot.trackDuration = Number(st.duration)

                dockRoot.wsConnected = true
            } catch (e) {}
        }
        onStatusChanged: function(status) {
            if (status === WebSocket.Error || status === WebSocket.Closed) {
                dockRoot.wsConnected = false
                reconnectTimer.restart()
            } else if (status === WebSocket.Open) {
                dockRoot.wsConnected = true
            }
        }
    }

    Timer {
        id: reconnectTimer
        interval: 2000
        onTriggered: {
            runtimeSettings.sync()
            wsClient.active = false
            if (runtimeSettings.token !== "") wsClient.active = true
        }
    }

    Timer {
        interval: 1000
        repeat: true
        running: true
        onTriggered: {
            if (dockRoot.isPlaying && !dockRoot.daemonPaused) {
                dockRoot.playbackTime += 1.0
            }
            if (dockRoot.pomoRunning && dockRoot.pomoSeconds > 0) {
                dockRoot.pomoSeconds -= 1
            } else if (dockRoot.pomoSeconds === 0) {
                dockRoot.pomoRunning = false
            }
        }
    }

    // Synced player action matching http_api.py (/v1/player/play|pause|next|prev) + WebSocket command
    function sendPlayerAction(action) {
        var now = Date.now()
        // 450ms priority mutex: if taskbar widget & dock are clicked simultaneously, only one executes
        if (now - dockRoot.lastCommandEpoch < 450) return
        if (action === "toggle" && (now - dockRoot.lastRemoteStateEpoch < 450)) return
        dockRoot.lastCommandEpoch = now

        var resolved = action
        if (action === "toggle") {
            resolved = (dockRoot.isPlaying && !dockRoot.daemonPaused) ? "pause" : "play"
        }

        // Optimistic local state update; WebSocket snapshot confirms authoritative state
        if (resolved === "pause") {
            dockRoot.daemonPaused = true
        } else if (resolved === "play") {
            dockRoot.isPlaying = true
            dockRoot.daemonPaused = false
        }

        if (dockRoot.wsConnected) {
            var payload = { "type": "command", "action": resolved }
            wsClient.sendTextMessage(JSON.stringify(payload))
        } else {
            var xhr = new XMLHttpRequest()
            var port = runtimeSettings.wsPort || 8765
            xhr.open("POST", "http://127.0.0.1:" + port + "/v1/player/" + resolved)
            if (runtimeSettings.token !== "") {
                xhr.setRequestHeader("Authorization", "Bearer " + runtimeSettings.token)
            }
            xhr.send()
        }
    }

    Column {
        anchors.fill: parent
        anchors.margins: 4
        spacing: Math.max(10, (height - 4 * cardSize) / 3)

        readonly property real cardSize: Math.min(width, 120)

        // 1. Quick Sticky Notes Card
        Rectangle {
            width: parent.cardSize
            height: parent.cardSize
            anchors.horizontalCenter: parent.horizontalCenter
            radius: 15
            color: noteInput.activeFocus ? "#48FFFFFF" : "#32FFFFFF"
            border.color: noteInput.activeFocus ? "#B6826C" : "#55FFFFFF"
            border.width: 1
            clip: true

            Item {
                id: noteHeader
                anchors.top: parent.top
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.topMargin: 7
                anchors.leftMargin: 10
                anchors.rightMargin: 8
                height: 14

                Text {
                    anchors.left: parent.left
                    anchors.verticalCenter: parent.verticalCenter
                    text: "NOTES"
                    color: "#3A3542"
                    font.family: "Poppins"
                    font.pixelSize: 8
                    font.weight: Font.Bold
                    font.letterSpacing: 1.0
                }

                Rectangle {
                    visible: noteInput.text.length > 0
                    width: 14
                    height: 14
                    radius: 7
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    color: clearMouse.containsMouse ? "#441E1D24" : "#221E1D24"

                    Text {
                        anchors.centerIn: parent
                        text: "×"
                        color: "#1E1D24"
                        font.pixelSize: 9
                        font.bold: true
                    }

                    MouseArea {
                        id: clearMouse
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: {
                            noteInput.text = ""
                            noteStorage.noteText = ""
                        }
                    }
                }
            }

            QQC2.TextArea {
                id: noteInput
                anchors.top: noteHeader.bottom
                anchors.bottom: parent.bottom
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.topMargin: 3
                anchors.bottomMargin: 7
                anchors.leftMargin: 8
                anchors.rightMargin: 8
                padding: 2
                text: noteStorage.noteText
                placeholderText: "Tap to jot..."
                placeholderTextColor: "#661E1D24"
                color: "#1E1D24"
                font.family: "Poppins"
                font.pixelSize: 10
                wrapMode: TextEdit.Wrap
                selectByMouse: true
                background: Item {}
                onTextChanged: noteStorage.noteText = text
            }

            MouseArea {
                anchors.fill: noteInput
                visible: !noteInput.activeFocus
                cursorShape: Qt.IBeamCursor
                onClicked: noteInput.forceActiveFocus()
            }
        }

        // 2. Synced Music Controller (Prev | Play/Pause | Next) + Live Spectrum
        Rectangle {
            id: audioCard
            width: parent.cardSize
            height: parent.cardSize
            anchors.horizontalCenter: parent.horizontalCenter
            radius: 15
            color: "#32FFFFFF"
            border.color: "#55FFFFFF"
            border.width: 1

            Column {
                anchors.centerIn: parent
                spacing: 8

                Row {
                    anchors.horizontalCenter: parent.horizontalCenter
                    spacing: 2.5
                    height: 20

                    Repeater {
                        model: [0.45, 0.85, 0.60, 1.0, 0.72, 0.92, 0.50, 0.78, 0.40]
                        delegate: Rectangle {
                            required property real modelData
                            required property int index
                            width: 2.5
                            height: (dockRoot.isPlaying && !dockRoot.daemonPaused)
                                ? (6 + 14 * Math.abs(Math.sin((dockRoot.playbackTime * 3.4) + index * 0.9)) * modelData)
                                : 5
                            radius: 1.25
                            anchors.verticalCenter: parent.verticalCenter
                            color: "#3A3542"

                            Behavior on height { NumberAnimation { duration: 160 } }
                        }
                    }
                }

                Row {
                    anchors.horizontalCenter: parent.horizontalCenter
                    spacing: 6

                    Rectangle {
                        width: 22
                        height: 22
                        radius: 11
                        anchors.verticalCenter: parent.verticalCenter
                        color: prevMouse.containsMouse ? "#451E1D24" : "#241E1D24"

                        Text {
                            anchors.centerIn: parent
                            text: "⏮"
                            color: "#1E1D24"
                            font.pixelSize: 9
                        }

                        MouseArea {
                            id: prevMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: dockRoot.sendPlayerAction("prev")
                        }
                    }

                    Rectangle {
                        width: 28
                        height: 28
                        radius: 14
                        anchors.verticalCenter: parent.verticalCenter
                        color: playMouse.containsMouse ? "#322D38" : "#4A4352"

                        Text {
                            anchors.centerIn: parent
                            text: (dockRoot.isPlaying && !dockRoot.daemonPaused) ? "❚❚" : "▶"
                            color: "#F5F2F6"
                            font.pixelSize: 9
                        }

                        MouseArea {
                            id: playMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: dockRoot.sendPlayerAction("toggle")
                        }
                    }

                    Rectangle {
                        width: 22
                        height: 22
                        radius: 11
                        anchors.verticalCenter: parent.verticalCenter
                        color: nextMouse.containsMouse ? "#451E1D24" : "#241E1D24"

                        Text {
                            anchors.centerIn: parent
                            text: "⏭"
                            color: "#1E1D24"
                            font.pixelSize: 9
                        }

                        MouseArea {
                            id: nextMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: dockRoot.sendPlayerAction("next")
                        }
                    }
                }

                Rectangle {
                    width: audioCard.width * 0.72
                    height: 2.5
                    radius: 1.25
                    anchors.horizontalCenter: parent.horizontalCenter
                    color: "#281E1D24"

                    readonly property real pct: dockRoot.trackDuration > 0 ? Math.max(0, Math.min(1, dockRoot.playbackTime / dockRoot.trackDuration)) : 0.0

                    Rectangle {
                        width: parent.width * parent.pct
                        height: parent.height
                        radius: 1.25
                        color: "#8C6D62"
                    }
                }
            }
        }

        // 3. Interactive Focus Timer (Click = Start/Pause, Double-Click = Reset, Wheel = +/- 5m)
        Rectangle {
            width: parent.cardSize
            height: parent.cardSize
            anchors.horizontalCenter: parent.horizontalCenter
            radius: 15
            color: pomoMouse.containsMouse ? "#45FFFFFF" : "#32FFFFFF"
            border.color: dockRoot.pomoRunning ? "#B6826C" : "#55FFFFFF"
            border.width: 1

            Canvas {
                id: pomoCanvas
                anchors.fill: parent
                anchors.margins: 10
                property real ratio: dockRoot.pomoSeconds / (25 * 60)
                onRatioChanged: requestPaint()
                onPaint: {
                    var ctx = getContext("2d")
                    ctx.clearRect(0, 0, width, height)
                    var cx = width / 2, cy = height / 2
                    var r = Math.min(cx, cy) - 3
                    ctx.lineWidth = 3.5
                    ctx.strokeStyle = "rgba(30, 29, 36, 0.14)"
                    ctx.beginPath()
                    ctx.arc(cx, cy, r, 0, Math.PI * 2)
                    ctx.stroke()

                    ctx.strokeStyle = "#B6826C"
                    ctx.lineCap = "round"
                    ctx.beginPath()
                    ctx.arc(cx, cy, r, -Math.PI / 2, -Math.PI / 2 + (Math.PI * 2 * Math.min(1, ratio)))
                    ctx.stroke()
                }
            }

            Column {
                anchors.centerIn: parent
                spacing: 1

                Text {
                    anchors.horizontalCenter: parent.horizontalCenter
                    readonly property int mins: Math.floor(dockRoot.pomoSeconds / 60)
                    readonly property int secs: dockRoot.pomoSeconds % 60
                    text: (mins < 10 ? "0" : "") + mins + ":" + (secs < 10 ? "0" : "") + secs
                    color: "#1E1D24"
                    font.family: "Poppins"
                    font.pixelSize: 15
                    font.weight: Font.Bold
                }

                Text {
                    anchors.horizontalCenter: parent.horizontalCenter
                    text: dockRoot.pomoRunning ? "RUNNING" : "FOCUS"
                    color: "#4B4652"
                    font.family: "Poppins"
                    font.pixelSize: 7
                    font.letterSpacing: 1.0
                }
            }

            MouseArea {
                id: pomoMouse
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: dockRoot.pomoRunning = !dockRoot.pomoRunning
                onDoubleClicked: {
                    dockRoot.pomoRunning = false
                    dockRoot.pomoSeconds = 25 * 60
                }
                onWheel: function(wheel) {
                    var delta = wheel.angleDelta.y > 0 ? 300 : -300
                    dockRoot.pomoSeconds = Math.max(60, Math.min(60 * 60, dockRoot.pomoSeconds + delta))
                }
            }
        }

        // 4. Live Native Linux CPU & RAM Telemetry (KSystemStats, no GPU)
        Rectangle {
            width: parent.cardSize
            height: parent.cardSize
            anchors.horizontalCenter: parent.horizontalCenter
            radius: 15
            color: "#32FFFFFF"
            border.color: "#55FFFFFF"
            border.width: 1

            Row {
                anchors.centerIn: parent
                spacing: 7

                Column {
                    spacing: 3
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: "CPU"
                        color: "#3A3542"
                        font.family: "Poppins"
                        font.pixelSize: 8
                        font.weight: Font.Bold
                    }
                    Item {
                        width: 38
                        height: 38
                        Canvas {
                            anchors.fill: parent
                            property real val: dockRoot.cpuPct / 100.0
                            onValChanged: requestPaint()
                            onPaint: {
                                var ctx = getContext("2d")
                                ctx.clearRect(0, 0, width, height)
                                var cx = width / 2, cy = height / 2, r = 15
                                ctx.lineWidth = 3
                                ctx.strokeStyle = "rgba(30, 29, 36, 0.15)"
                                ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.stroke()
                                ctx.strokeStyle = "#8C6D62"
                                ctx.beginPath(); ctx.arc(cx, cy, r, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * val); ctx.stroke()
                            }
                        }
                        Text {
                            anchors.centerIn: parent
                            text: dockRoot.cpuPct + "%"
                            color: "#1E1D24"
                            font.family: "Poppins"
                            font.pixelSize: 8
                            font.weight: Font.Bold
                        }
                    }
                }

                Column {
                    spacing: 3
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: "RAM"
                        color: "#3A3542"
                        font.family: "Poppins"
                        font.pixelSize: 8
                        font.weight: Font.Bold
                    }
                    Item {
                        width: 38
                        height: 38
                        Canvas {
                            anchors.fill: parent
                            property real val: dockRoot.ramPct / 100.0
                            onValChanged: requestPaint()
                            onPaint: {
                                var ctx = getContext("2d")
                                ctx.clearRect(0, 0, width, height)
                                var cx = width / 2, cy = height / 2, r = 15
                                ctx.lineWidth = 3
                                ctx.strokeStyle = "rgba(30, 29, 36, 0.15)"
                                ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.stroke()
                                ctx.strokeStyle = "#6F5B6E"
                                ctx.beginPath(); ctx.arc(cx, cy, r, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * val); ctx.stroke()
                            }
                        }
                        Text {
                            anchors.centerIn: parent
                            text: dockRoot.ramPct + "%"
                            color: "#1E1D24"
                            font.family: "Poppins"
                            font.pixelSize: 8
                            font.weight: Font.Bold
                        }
                    }
                }
            }
        }
    }
}
