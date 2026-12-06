import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts

Window {
    id: mainWindow
    width: 1280
    height: 800
    minimumWidth: 1080
    minimumHeight: 700
    visible: true
    title: "LyricalWallpaper"
    color: "#0A0C10"

    property bool developerMode: backend ? backend.developerMode : false
    property bool privacyMode: backend ? backend.privacyMode : false
    property string scriptMode: backend ? backend.scriptMode : "romanized"
    property bool audioEnabled: backend ? backend.audioEnabled : false
    property bool autoNext: backend ? backend.autoNext : true
    property bool isPlaying: backend ? backend.playing : false
    property int activeIndex: backend ? backend.activeIndex : 0
    property int activeLineIndex: backend ? backend.activeLineIndex : 0
    property real currentPositionMs: backend ? backend.positionMs : 0
    property real durationMs: backend ? backend.durationMs : 210000
    property var queueModel: backend ? backend.queue : []
    property var lyricsModel: backend ? backend.lines : []

    function formatMs(ms) {
        var totalSec = Math.max(0, Math.floor(ms / 1000))
        var m = Math.floor(totalSec / 60)
        var s = totalSec % 60
        return (m < 10 ? "0" : "") + m + ":" + (s < 10 ? "0" : "") + s
    }

    onActiveLineIndexChanged: {
        if (lyricsListView && activeLineIndex >= 0 && activeLineIndex < lyricsListView.count) {
            lyricsListView.positionViewAtIndex(activeLineIndex, ListView.Center)
        }
    }

    FileDialog {
        id: photoDialog
        title: "Select Wall Background Photo"
        nameFilters: ["Images (*.png *.jpg *.jpeg *.webp)"]
        onAccepted: {
            if (backend && selectedFile) {
                backend.wallpaperImagePath = selectedFile.toString()
            }
        }
    }

    FileDialog {
        id: privacyDialog
        title: "Select Privacy Gate Image"
        nameFilters: ["Images (*.png *.jpg *.jpeg *.webp)"]
        onAccepted: {
            if (backend && selectedFile) {
                backend.setPrivacyImagePath(selectedFile.toString())
            }
        }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        // Top Navigation Bar
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 68
            color: "#131720"
            border.color: "#1E2433"
            border.width: 1

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 24
                anchors.rightMargin: 24
                spacing: 16

                Row {
                    spacing: 12
                    Rectangle {
                        width: 38; height: 38; radius: 10; color: "#38BDF8"
                        Text { anchors.centerIn: parent; text: "LW"; font.bold: true; color: "#0A0C10"; font.pixelSize: 16; font.family: "Inter" }
                    }
                    Text {
                        anchors.verticalCenter: parent.verticalCenter
                        text: "LyricalWallpaper"
                        color: "#F8FAFC"
                        font.bold: true
                        font.pixelSize: 20
                        font.family: "Inter"
                    }
                    Rectangle {
                        anchors.verticalCenter: parent.verticalCenter
                        width: 104; height: 26; radius: 13
                        color: (backend && backend.connected) ? "#065F46" : "#7F1D1D"
                        Text {
                            anchors.centerIn: parent
                            text: (backend && backend.connected) ? "Connected" : "Connecting..."
                            color: (backend && backend.connected) ? "#34D399" : "#FCA5A5"
                            font.pixelSize: 12
                            font.bold: true
                            font.family: "Inter"
                        }
                    }
                }

                Item { Layout.fillWidth: true }

                Row {
                    spacing: 12
                    Button {
                        text: mainWindow.audioEnabled ? "Audio: ON" : "Audio: OFF"
                        font.pixelSize: 14; font.bold: true; font.family: "Inter"
                        palette.buttonText: mainWindow.audioEnabled ? "#38BDF8" : "#94A3B8"
                        background: Rectangle {
                            color: mainWindow.audioEnabled ? "#1E293B" : "#0F131A"
                            border.color: mainWindow.audioEnabled ? "#38BDF8" : "#1E2433"
                            border.width: 1; radius: 8
                        }
                        onClicked: if (backend) backend.setAudio(!mainWindow.audioEnabled)
                    }
                    Button {
                        text: mainWindow.privacyMode ? "Privacy: ON" : "Privacy: OFF"
                        font.pixelSize: 14; font.bold: true; font.family: "Inter"
                        palette.buttonText: mainWindow.privacyMode ? "#F87171" : "#94A3B8"
                        background: Rectangle {
                            color: mainWindow.privacyMode ? "#2A151B" : "#0F131A"
                            border.color: mainWindow.privacyMode ? "#F87171" : "#1E2433"
                            border.width: 1; radius: 8
                        }
                        onClicked: if (backend) backend.togglePrivacy()
                    }
                    Button {
                        text: mainWindow.scriptMode === "romanized" ? "Script: Rom" : "Script: Orig"
                        font.pixelSize: 14; font.bold: true; font.family: "Inter"
                        palette.buttonText: "#F8FAFC"
                        background: Rectangle { color: "#0F131A"; border.color: "#1E2433"; border.width: 1; radius: 8 }
                        onClicked: if (backend) backend.toggleScript()
                    }
                    Button {
                        text: "Wallpaper..."
                        font.pixelSize: 14; font.bold: true; font.family: "Inter"
                        palette.buttonText: "#38BDF8"
                        background: Rectangle { color: "#0F131A"; border.color: "#1E2433"; border.width: 1; radius: 8 }
                        onClicked: photoDialog.open()
                    }
                    Button {
                        text: "Privacy Gate..."
                        font.pixelSize: 14; font.bold: true; font.family: "Inter"
                        palette.buttonText: "#F87171"
                        background: Rectangle { color: "#0F131A"; border.color: "#1E2433"; border.width: 1; radius: 8 }
                        onClicked: privacyDialog.open()
                    }
                    Row {
                        spacing: 8
                        anchors.verticalCenter: parent.verticalCenter
                        Text {
                            anchors.verticalCenter: parent.verticalCenter
                            text: "Developer Mode"
                            color: "#CBD5E1"
                            font.pixelSize: 15
                            font.family: "Inter"
                        }
                        Switch {
                            id: devSwitch
                            checked: mainWindow.developerMode
                            onToggled: {
                                mainWindow.developerMode = checked
                                if (backend) backend.developerMode = checked
                            }
                        }
                    }
                }
            }
        }

        // Main Split Content (36% Sidebar / 64% Lyrics Stage)
        SplitView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            orientation: Qt.Horizontal

            // Left Sidebar: Playlist & Queue
            Rectangle {
                SplitView.preferredWidth: parent.width * 0.36
                SplitView.minimumWidth: 340
                color: "#131720"

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 20
                    spacing: 16

                    Text {
                        text: "Playlist & Queue"
                        color: "#F8FAFC"
                        font.bold: true
                        font.pixelSize: 18
                        font.family: "Inter"
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10
                        TextField {
                            id: urlInput
                            Layout.fillWidth: true
                            Layout.preferredHeight: 42
                            placeholderText: "Paste YouTube Playlist or Song URL..."
                            text: backend ? backend.lastPlaylistUrl : ""
                            font.pixelSize: 15
                            font.family: "Inter"
                            color: "#F8FAFC"
                            background: Rectangle { color: "#0A0C10"; border.color: "#1E2433"; border.width: 1; radius: 8 }
                            onAccepted: if (backend && urlInput.text.trim() !== "") backend.loadPlaylist(urlInput.text)
                        }
                        Button {
                            text: (backend && backend.loading) ? "Loading..." : "Load"
                            Layout.preferredHeight: 42
                            Layout.preferredWidth: 88
                            enabled: !(backend && backend.loading)
                            background: Rectangle { color: "#38BDF8"; radius: 8 }
                            palette.buttonText: "#0A0C10"
                            font.bold: true
                            font.pixelSize: 15
                            font.family: "Inter"
                            onClicked: if (backend && urlInput.text.trim() !== "") backend.loadPlaylist(urlInput.text)
                        }
                    }

                    Text {
                        visible: backend && backend.statusMessage !== ""
                        Layout.fillWidth: true
                        text: backend ? backend.statusMessage : ""
                        color: "#FBBF24"
                        font.pixelSize: 13
                        font.family: "Inter"
                        wrapMode: Text.WordWrap
                    }

                    ListView {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        model: mainWindow.queueModel
                        clip: true
                        spacing: 6

                        Text {
                            visible: parent.count === 0
                            anchors.centerIn: parent
                            width: parent.width - 24
                            text: "No playlist loaded yet.\nPaste a YouTube playlist URL above and click Load."
                            color: "#64748B"
                            font.pixelSize: 15
                            font.family: "Inter"
                            horizontalAlignment: Text.AlignHCenter
                            wrapMode: Text.WordWrap
                        }

                        delegate: Rectangle {
                            width: ListView.view ? ListView.view.width : 0
                            height: 66
                            color: index === mainWindow.activeIndex ? "#1E293B" : "#0F131A"
                            radius: 10
                            border.color: index === mainWindow.activeIndex ? "#38BDF8" : "#1E2433"
                            border.width: 1

                            RowLayout {
                                anchors.fill: parent
                                anchors.margins: 12
                                spacing: 10
                                Column {
                                    Layout.fillWidth: true
                                    spacing: 3
                                    Text {
                                        width: parent.width
                                        text: modelData.title || ("Track " + (index + 1))
                                        color: "#F8FAFC"
                                        font.bold: true
                                        font.pixelSize: 16
                                        font.family: "Inter"
                                        elide: Text.ElideRight
                                    }
                                    Text {
                                        width: parent.width
                                        text: modelData.artist || "YouTube"
                                        color: "#94A3B8"
                                        font.pixelSize: 14
                                        font.family: "Inter"
                                        elide: Text.ElideRight
                                    }
                                }
                                Rectangle {
                                    Layout.preferredWidth: 64
                                    Layout.preferredHeight: 24
                                    radius: 12
                                    color: (modelData.lyric_mode || "synced") === "synced" ? "#0284C7" : "#334155"
                                    Text {
                                        anchors.centerIn: parent
                                        text: modelData.lyric_mode || "synced"
                                        color: "#FFFFFF"
                                        font.pixelSize: 11
                                        font.bold: true
                                        font.family: "Inter"
                                    }
                                }
                            }
                            MouseArea {
                                anchors.fill: parent
                                cursorShape: Qt.PointingHandCursor
                                onClicked: if (backend) backend.playIndex(index)
                            }
                        }
                    }
                }
            }

            // Right Stage: Rotating Disc + Synced Lyrics + Transport
            Rectangle {
                SplitView.fillWidth: true
                color: "#0A0C10"

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 28
                    spacing: 20

                    // Now Playing Header
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 20

                        Rectangle {
                            Layout.preferredWidth: 84
                            Layout.preferredHeight: 84
                            radius: 42
                            color: "#131720"
                            border.color: "#38BDF8"
                            border.width: 2

                            RotationAnimation on rotation {
                                running: mainWindow.isPlaying
                                from: 0
                                to: 360
                                duration: 7000
                                loops: Animation.Infinite
                            }
                            Rectangle {
                                anchors.centerIn: parent
                                width: 26
                                height: 26
                                radius: 13
                                color: "#0A0C10"
                                border.color: "#38BDF8"
                                border.width: 1
                            }
                        }

                        Column {
                            Layout.fillWidth: true
                            spacing: 6
                            Text {
                                width: parent.width
                                text: mainWindow.privacyMode
                                    ? "[Redacted Title]"
                                    : (backend && backend.trackTitle !== "" ? backend.trackTitle : "No Track Active")
                                color: "#F8FAFC"
                                font.bold: true
                                font.pixelSize: 22
                                font.family: "Inter"
                                elide: Text.ElideRight
                            }
                            Text {
                                width: parent.width
                                text: mainWindow.privacyMode
                                    ? "[Redacted Artist]"
                                    : (backend && backend.trackArtist !== "" ? backend.trackArtist : (mainWindow.audioEnabled ? "Audio + Live Lyrics" : "Silent Lyrics Mode (Audio OFF)"))
                                color: "#94A3B8"
                                font.pixelSize: 16
                                font.family: "Inter"
                                elide: Text.ElideRight
                            }
                        }

                        Button {
                            text: mainWindow.autoNext ? "Auto-Next: ON" : "Auto-Next: OFF"
                            font.pixelSize: 13
                            font.bold: true
                            font.family: "Inter"
                            palette.buttonText: "#38BDF8"
                            background: Rectangle { color: "#131720"; border.color: "#38BDF8"; border.width: 1; radius: 14 }
                            onClicked: if (backend) backend.setAutoNext(!mainWindow.autoNext)
                        }
                    }

                    // Synced Lyrics Canvas
                    Rectangle {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        color: "#131720"
                        radius: 14
                        border.color: "#1E2433"
                        border.width: 1

                        Text {
                            visible: !mainWindow.privacyMode && mainWindow.lyricsModel.length === 0
                            anchors.centerIn: parent
                            width: parent.width - 48
                            text: "Synced lyrics will appear here once a playlist or song is loaded."
                            color: "#64748B"
                            font.pixelSize: 18
                            font.family: "Inter"
                            horizontalAlignment: Text.AlignHCenter
                            wrapMode: Text.WordWrap
                        }

                        ListView {
                            id: lyricsListView
                            visible: mainWindow.privacyMode || mainWindow.lyricsModel.length > 0
                            anchors.fill: parent
                            anchors.margins: 28
                            model: mainWindow.privacyMode ? [{ t: 0, text: "[Lyrics Hidden — Privacy Mode Active]" }] : mainWindow.lyricsModel
                            clip: true
                            spacing: 10
                            highlightMoveDuration: 280

                            delegate: Item {
                                width: ListView.view ? ListView.view.width : 0
                                height: Math.max(48, lyricText.implicitHeight + 14)

                                Text {
                                    id: lyricText
                                    width: parent.width
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: modelData.text || ""
                                    color: (!mainWindow.privacyMode && index === mainWindow.activeLineIndex) ? "#38BDF8" : "#94A3B8"
                                    opacity: (!mainWindow.privacyMode && index === mainWindow.activeLineIndex) ? 1.0 : 0.55
                                    font.bold: (!mainWindow.privacyMode && index === mainWindow.activeLineIndex)
                                    font.pixelSize: (!mainWindow.privacyMode && index === mainWindow.activeLineIndex) ? 26 : 18
                                    font.family: "Inter"
                                    wrapMode: Text.WordWrap
                                }
                                MouseArea {
                                    anchors.fill: parent
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: {
                                        if (!mainWindow.privacyMode && backend) {
                                            var targetMs = (modelData.t !== undefined) ? (modelData.t * 1000.0) : (modelData.time_ms || 0)
                                            backend.seekMs(targetMs)
                                        }
                                    }
                                }
                            }
                        }
                    }

                    // Bottom Transport & Seek Controls
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 10

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 12
                            Text {
                                text: mainWindow.formatMs(mainWindow.currentPositionMs)
                                color: "#94A3B8"
                                font.pixelSize: 14
                                font.family: "Inter"
                            }
                            Slider {
                                Layout.fillWidth: true
                                from: 0
                                to: Math.max(1000, mainWindow.durationMs)
                                value: Math.min(to, mainWindow.currentPositionMs)
                                onMoved: if (backend) backend.seekMs(value)
                            }
                            Text {
                                text: mainWindow.formatMs(mainWindow.durationMs)
                                color: "#94A3B8"
                                font.pixelSize: 14
                                font.family: "Inter"
                            }
                        }

                        RowLayout {
                            Layout.alignment: Qt.AlignHCenter
                            spacing: 20
                            Button {
                                text: "⏮ Prev"
                                font.pixelSize: 15; font.family: "Inter"
                                palette.buttonText: "#F8FAFC"
                                background: Rectangle { color: "#131720"; border.color: "#1E2433"; border.width: 1; radius: 8 }
                                onClicked: if (backend) backend.prevTrack()
                            }
                            Button {
                                text: mainWindow.isPlaying ? "❚❚ Pause" : "▶ Play"
                                Layout.preferredWidth: 116
                                font.pixelSize: 15; font.bold: true; font.family: "Inter"
                                palette.buttonText: "#0A0C10"
                                background: Rectangle { color: "#38BDF8"; radius: 8 }
                                onClicked: if (backend) backend.togglePlay()
                            }
                            Button {
                                text: "Next ⏭"
                                font.pixelSize: 15; font.family: "Inter"
                                palette.buttonText: "#F8FAFC"
                                background: Rectangle { color: "#131720"; border.color: "#1E2433"; border.width: 1; radius: 8 }
                                onClicked: if (backend) backend.nextTrack()
                            }
                        }
                    }
                }
            }
        }

        // Expandable Developer Mode Drawer
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: mainWindow.developerMode ? 220 : 0
            Layout.maximumHeight: mainWindow.developerMode ? 220 : 0
            color: "#131720"
            border.color: "#38BDF8"
            border.width: mainWindow.developerMode ? 1 : 0
            visible: mainWindow.developerMode
            clip: true

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 18
                spacing: 12

                RowLayout {
                    Layout.fillWidth: true
                    Text {
                        text: "Developer Mode — Wallpaper, Masks & Diagnostics"
                        color: "#38BDF8"
                        font.bold: true
                        font.pixelSize: 16
                        font.family: "Inter"
                    }
                    Item { Layout.fillWidth: true }
                    Text {
                        text: "WS: " + (backend ? backend.wsPort : 8765) + " | HTTP: " + (backend ? backend.httpPort : 8766)
                        color: "#94A3B8"
                        font.pixelSize: 13
                        font.family: "Inter"
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    Button { text: "Apply Wallpaper"; font.pixelSize: 14; font.family: "Inter"; onClicked: if (backend) backend.applyWallpaper() }
                    Button { text: "Revert Wallpaper"; font.pixelSize: 14; font.family: "Inter"; onClicked: if (backend) backend.revertWallpaper() }
                    Button { text: "Select Photo..."; font.pixelSize: 14; font.family: "Inter"; onClicked: photoDialog.open() }
                    Button { text: "Open Mask Editor"; font.pixelSize: 14; font.family: "Inter"; onClicked: if (backend) backend.runCliCommand("mask-edit") }
                    Button { text: "Resolve All Lyrics"; font.pixelSize: 14; font.family: "Inter"; onClicked: if (backend) backend.resolveAll() }
                    Button { text: "Run Doctor"; font.pixelSize: 14; font.family: "Inter"; onClicked: if (backend) backend.runCliCommand("doctor") }
                }

                Rectangle {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    color: "#0A0C10"
                    radius: 8
                    border.color: "#1E2433"
                    border.width: 1
                    ScrollView {
                        anchors.fill: parent
                        anchors.margins: 10
                        Text {
                            text: backend ? backend.cliOutput : ""
                            color: "#CBD5E1"
                            font.pixelSize: 13
                            font.family: "monospace"
                            wrapMode: Text.WordWrap
                        }
                    }
                }
            }
        }
    }
}
