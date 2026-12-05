/*
- LyricWall live synced-lyrics wallpaper (Cohesive Triptych Edition)
- License: GPL-3.0-or-later
 */
pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Effects
import QtCore
import org.kde.plasma.plasmoid
import org.kde.plasma.plasma5support as Plasma5Support
import QtWebSockets

WallpaperItem {
    id: root

    property var lines: []
    property real playbackTime: 0.0
    property string wallpaperState: "LIVE"
    property bool privacyMode: false
    property bool previewMode: false
    FontLoader {
        id: spotifyBoldFont
        source: "../fonts/Poppins-Bold.ttf"
    }
    FontLoader {
        id: spotifySemiBoldFont
        source: "../fonts/Poppins-SemiBold.ttf"
    }
    property string fontFamily: spotifyBoldFont.status === FontLoader.Ready ? spotifyBoldFont.name : "Poppins"
    property string textColor: "#141414"
    property bool debugOverlay: false
    property bool useABCDFixture: false
    property string testModeVariant: ""
    property real scrollProgress: 1.0
    property real previewProgress: -1.0
    property string lyricMode: "synced"
    property bool daemonPaused: false
    property bool wsConnected: false
    property int wsPort: runtimeSettings.wsPort > 0 ? runtimeSettings.wsPort : 8765
    property string wsToken: runtimeSettings.token
    property int reconnectInterval: 1000
    property real localTrackPosition: 0.0
    property bool isPlaying: false
    property real serverPosition: 0.0
    property real trackDuration: 0.0
    property int trackGen: -1

    // Active track metadata for Left Kinetic Music Strip
    property string trackTitle: ""
    property string trackArtist: ""

    function cleanDisplayTitle(raw) {
        if (!raw) return "NO TRACK PLAYING"
        var s = String(raw)
            .replace(/\s*[\(\[](?:official|music|lyric|lyrics|audio|video|hd|4k|visualizer|mv)[^\)\]]*[\)\]]/gi, "")
            .replace(/\s*\|\s*.*$/, "")
            .trim()
        return s !== "" ? s : String(raw).trim()
    }

    Settings {
        id: runtimeSettings
        location: StandardPaths.writableLocation(StandardPaths.RuntimeLocation) + "/lyricwall/runtime.ini"
        property string token: ""
        property int wsPort: 8765
        property string wallpaperImage: "/home/anubhav/Pictures/Camera/white border.png"
    }

    WebSocket {
        id: wsClient
        url: root.wsToken !== "" ? ("ws://127.0.0.1:" + root.wsPort + "/?token=" + root.wsToken) : ""
        active: root.wsToken !== ""
        onTextMessageReceived: function(message) {
            try {
                var data = JSON.parse(message)
                if (data.privacy_mode !== undefined) {
                    root.privacyMode = Boolean(data.privacy_mode)
                }
                if (data.title !== undefined) {
                    var nextTitle = root.privacyMode ? "" : String(data.title || "")
                    if (nextTitle !== root.trackTitle) {
                        root.trackTitle = nextTitle
                        leftMusicStrip.triggerKineticEntrance()
                    }
                }
                if (data.artist !== undefined) {
                    root.trackArtist = root.privacyMode ? "" : String(data.artist || "")
                }
                if (data.duration_ms !== undefined) {
                    root.trackDuration = Number(data.duration_ms) / 1000.0
                }
                var linesChanged = false
                if (data.lines !== undefined) {
                    var incomingGen = (data.track_gen !== undefined) ? Number(data.track_gen) : -2
                    if (incomingGen !== root.trackGen || incomingGen === -2) {
                        root.trackGen = incomingGen
                        root.lines = root.privacyMode ? [] : data.lines
                        root.oldActiveIndex = 0
                        root.scrollProgress = 1.0
                        linesChanged = true
                    }
                }
                if (data.position_ms !== undefined) {
                    root.serverPosition = data.position_ms / 1000.0
                    if (linesChanged || Math.abs(root.localTrackPosition - root.serverPosition) > 0.45) {
                        root.localTrackPosition = root.serverPosition
                        root.playbackTime = root.serverPosition
                    }
                } else if (data.position !== undefined) {
                    root.serverPosition = data.position
                    if (linesChanged || Math.abs(root.localTrackPosition - root.serverPosition) > 0.45) {
                        root.localTrackPosition = root.serverPosition
                        root.playbackTime = root.serverPosition
                    }
                }
                if (data.playing !== undefined) {
                    root.isPlaying = Boolean(data.playing)
                }
                if (data.paused !== undefined) {
                    root.daemonPaused = Boolean(data.paused)
                }
                if (data.lyric_mode !== undefined) {
                    root.lyricMode = data.lyric_mode
                } else if (data.mode !== undefined) {
                    root.lyricMode = data.mode
                }
                root.wsConnected = true
                root.reconnectInterval = 1000
                if (linesChanged) {
                    lyricColumnContainer.updateLayout()
                }
            } catch (e) {}
        }
        onStatusChanged: function(status) {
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
            if (root.wsToken !== "") {
                wsClient.active = true
            }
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
            if (root.wsToken !== "" && !wsClient.active) {
                wsClient.active = true
            }
        }
    }

    Timer {
        id: localPosTimer
        interval: 100
        repeat: true
        running: root.visible && !root.privacyMode && root.wsConnected && root.isPlaying && !root.daemonPaused && root.lyricMode === "synced" && root.testModeVariant === "" && root.previewProgress < 0.0
        onTriggered: {
            root.localTrackPosition += 0.1
            root.playbackTime = root.localTrackPosition
        }
    }

    readonly property var sizeLadder: [42, 33, 26, 21, 17, 14, 12]
    readonly property var opacityLadder: [1.00, 0.78, 0.60, 0.45, 0.33, 0.22, 0.00]
    readonly property int fontWeightVal: Font.Bold

    function getActiveIndex() {
        if (root.testModeVariant === "short_active") return 5;
        if (root.testModeVariant === "long_active") return 7;
        if (root.testModeVariant === "start_settled") return 0;
        if (root.testModeVariant === "end_settled") return Math.max(0, root.lines.length - 1);
        if (root.testModeVariant === "transition") return 5;
        if (!root.lines || root.lines.length === 0) return 0;
        var n = root.lines.length
        var t = root.playbackTime
        var cur = root.oldActiveIndex
        if (cur >= 0 && cur < n) {
            var tCur = (root.lines[cur].t !== undefined) ? root.lines[cur].t : ((root.lines[cur].time_ms || 0) / 1000.0)
            if (t >= tCur) {
                if (cur + 1 >= n) return cur
                var tNext = (root.lines[cur + 1].t !== undefined) ? root.lines[cur + 1].t : ((root.lines[cur + 1].time_ms || 0) / 1000.0)
                if (t < tNext) return cur
            }
        }
        var lo = 0, hi = n - 1, idx = 0
        while (lo <= hi) {
            var mid = (lo + hi) >> 1
            var lineSec = (root.lines[mid].t !== undefined) ? root.lines[mid].t : ((root.lines[mid].time_ms || 0) / 1000.0)
            if (t >= lineSec) {
                idx = mid
                lo = mid + 1
            } else {
                hi = mid - 1
            }
        }
        return idx
    }

    property int activeIndex: getActiveIndex()
    property int oldActiveIndex: root.testModeVariant === "transition" ? 4 : activeIndex

    onActiveIndexChanged: {
        if (root.activeIndex !== root.oldActiveIndex && root.previewProgress < 0.0) {
            var delta = Math.abs(root.activeIndex - root.oldActiveIndex)
            anim.duration = (delta > 1) ? 250 : 380
            root.scrollProgress = 0.0
            anim.restart()
        }
    }

    onScrollProgressChanged: lyricColumnContainer.updateLayout()
    onPreviewProgressChanged: lyricColumnContainer.updateLayout()

    NumberAnimation {
        id: anim
        target: root
        property: "scrollProgress"
        from: 0.0
        to: 1.0
        duration: 420
        easing.type: Easing.OutQuart
        running: root.testModeVariant !== "transition" && root.previewProgress < 0.0
        onRunningChanged: {
            if (!running && root.previewProgress < 0.0) {
                root.oldActiveIndex = root.activeIndex
                root.scrollProgress = 1.0
                lyricColumnContainer.updateLayout()
            }
        }
    }

    // Main Background Container with Ambient Color-Sampled Frosted Pillarbox
    Rectangle {
        id: bgContainer
        anchors.fill: parent
        color: "#0e121c"

        readonly property bool isPrivacy: root.privacyMode || root.wallpaperState === "PRIVACY"
        readonly property string imgSource: (isPrivacy || runtimeSettings.wallpaperImage === "") ? "" : ("file://" + runtimeSettings.wallpaperImage)
        readonly property bool hasBakedBorders: runtimeSettings.wallpaperImage.toLowerCase().indexOf("white border") !== -1
        readonly property real bottomSafeMargin: 64

        // 1. Blurred ambient backdrop sampled directly from your center photo
        Image {
            id: ambientSource
            anchors.fill: parent
            source: bgContainer.imgSource
            fillMode: Image.PreserveAspectCrop
            // Exact 8.8% left/right white margin trim so 100% of the actual bedroom photo remains uncropped
            sourceClipRect: (bgContainer.hasBakedBorders && implicitWidth > 0)
                ? Qt.rect(implicitWidth * 0.088, 0, implicitWidth * 0.824, implicitHeight)
                : Qt.rect(0, 0, 0, 0)
            visible: false
        }

        MultiEffect {
            anchors.fill: parent
            source: ambientSource
            visible: !bgContainer.isPrivacy && ambientSource.status === Image.Ready
            blurEnabled: true
            blur: 1.0
            blurMax: 64
            autoPaddingEnabled: false
            saturation: -0.22
            brightness: -0.14
        }

        // Subtle nocturnal indigo/taupe atmospheric wash over the side pillarboxes
        Rectangle {
            anchors.fill: parent
            visible: !bgContainer.isPrivacy
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0.00; color: "#55182238" }
                GradientStop { position: 0.12; color: "#22182238" }
                GradientStop { position: 0.88; color: "#189C857A" }
                GradientStop { position: 1.00; color: "#389C857A" }
            }
        }

        // 2. Sharp, 100% uncropped central bedroom photo
        Image {
            id: wallpaperImage
            anchors.centerIn: parent
            height: parent.height
            width: parent.width
            source: bgContainer.imgSource
            fillMode: Image.PreserveAspectFit
            sourceClipRect: (bgContainer.hasBakedBorders && implicitWidth > 0)
                ? Qt.rect(implicitWidth * 0.088, 0, implicitWidth * 0.824, implicitHeight)
                : Qt.rect(0, 0, 0, 0)
            smooth: true
            visible: !bgContainer.isPrivacy
        }

        // Crisp 1px translucent hairline borders separating center photo from frosted side panels
        readonly property real centerLeftX: (width - wallpaperImage.paintedWidth) / 2
        readonly property real centerRightX: centerLeftX + wallpaperImage.paintedWidth

        Rectangle {
            visible: !bgContainer.isPrivacy && wallpaperImage.paintedWidth > 0 && bgContainer.centerLeftX > 2
            x: bgContainer.centerLeftX
            y: 0
            width: 1
            height: parent.height
            color: "#38ffffff"
        }

        Rectangle {
            visible: !bgContainer.isPrivacy && wallpaperImage.paintedWidth > 0 && bgContainer.centerLeftX > 2
            x: bgContainer.centerRightX - 1
            y: 0
            width: 1
            height: parent.height
            color: "#38ffffff"
        }

        // 3. LEFT FROSTED STRIP: Big Kinetic Editorial Song/Artist Typography + Acoustic Vinyl
        Item {
            id: leftMusicStrip
            visible: !bgContainer.isPrivacy && bgContainer.centerLeftX > 40
            anchors.left: parent.left
            anchors.top: parent.top
            anchors.bottom: parent.bottom
            width: Math.max(0, bgContainer.centerLeftX)
            clip: true

            property real entranceProgress: 1.0
            property real ambientPulse: 0.0

            function triggerKineticEntrance() {
                entranceProgress = 0.0
                kineticRevealAnim.restart()
            }

            NumberAnimation {
                id: kineticRevealAnim
                target: leftMusicStrip
                property: "entranceProgress"
                from: 0.0
                to: 1.0
                duration: 750
                easing.type: Easing.OutExpo
            }

            SequentialAnimation on ambientPulse {
                running: leftMusicStrip.visible && root.isPlaying && !root.daemonPaused
                loops: Animation.Infinite
                NumberAnimation { from: 0.0; to: 1.0; duration: 2200; easing.type: Easing.InOutSine }
                NumberAnimation { from: 1.0; to: 0.0; duration: 2200; easing.type: Easing.InOutSine }
            }

            // Soft breathing nocturnal amber/indigo aura behind the big typography
            Rectangle {
                width: parent.width * 1.4
                height: parent.height * 0.52
                anchors.horizontalCenter: parent.horizontalCenter
                anchors.top: parent.top
                anchors.topMargin: parent.height * 0.06
                radius: width / 2
                opacity: (root.isPlaying && !root.daemonPaused) ? (0.14 + 0.10 * leftMusicStrip.ambientPulse) : 0.08
                gradient: Gradient {
                    GradientStop { position: 0.0; color: "#D9B08C" }
                    GradientStop { position: 0.55; color: "#4D182238" }
                    GradientStop { position: 1.0; color: "transparent" }
                }
            }

            // Upper-Middle Editorial Display Stage: Giant Kinetic Vertical Song Title & Artist
            Item {
                id: editorialTypographyStage
                anchors.top: parent.top
                anchors.topMargin: 28
                anchors.bottom: progressBlock.top
                anchors.bottomMargin: 20
                anchors.left: parent.left
                anchors.right: parent.right

                // Subtle vertical hairline accent rule on the left edge
                Rectangle {
                    width: 2
                    height: parent.height * (0.25 + 0.55 * leftMusicStrip.entranceProgress)
                    anchors.left: parent.left
                    anchors.leftMargin: 16
                    anchors.verticalCenter: parent.verticalCenter
                    radius: 1
                    color: "#66D9B08C"
                }

                // Giant rotated song title spanning vertically in bold modern typography
                Item {
                    id: verticalTitleWrapper
                    width: editorialTypographyStage.height
                    height: editorialTypographyStage.width * 0.56
                    anchors.centerIn: parent
                    anchors.horizontalCenterOffset: -8
                    rotation: -90

                    opacity: leftMusicStrip.entranceProgress
                    transform: Translate {
                        y: (1.0 - leftMusicStrip.entranceProgress) * 26
                    }

                    Text {
                        anchors.fill: parent
                        text: root.cleanDisplayTitle(root.trackTitle).toUpperCase()
                        color: "#F3EFF5"
                        font.family: root.fontFamily
                        font.pixelSize: 32
                        fontSizeMode: Text.Fit
                        minimumPixelSize: 16
                        font.weight: Font.Bold
                        font.letterSpacing: 1.6
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                        elide: Text.ElideRight
                        maximumLineCount: 1
                    }
                }

                // Rotated Artist Name running cleanly parallel beside the title
                Item {
                    id: verticalArtistWrapper
                    width: editorialTypographyStage.height * 0.88
                    height: 22
                    anchors.centerIn: parent
                    anchors.horizontalCenterOffset: 24
                    rotation: -90

                    opacity: Math.max(0.0, (leftMusicStrip.entranceProgress - 0.15) / 0.85)
                    transform: Translate {
                        y: (1.0 - leftMusicStrip.entranceProgress) * 18
                    }

                    Text {
                        anchors.fill: parent
                        text: (root.trackArtist !== "" ? root.trackArtist : "LYRICWALL").toUpperCase()
                        color: "#D9B08C"
                        font.family: root.fontFamily
                        font.pixelSize: 11
                        font.weight: Font.SemiBold
                        font.letterSpacing: 2.2
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                        elide: Text.ElideRight
                        maximumLineCount: 1
                    }
                }
            }

            // Minimalist Progress Bar & Live Timestamp above Vinyl
            Column {
                id: progressBlock
                anchors.bottom: vinylDisc.top
                anchors.bottomMargin: 20
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.leftMargin: 16
                anchors.rightMargin: 16
                spacing: 6

                Rectangle {
                    width: parent.width
                    height: 2.5
                    radius: 1.25
                    color: "#2EFFFFFF"

                    readonly property real pct: root.trackDuration > 0 ? Math.max(0, Math.min(1, root.playbackTime / root.trackDuration)) : 0.0

                    Rectangle {
                        width: parent.width * parent.pct
                        height: parent.height
                        radius: 1.25
                        color: "#D9B08C"
                    }
                }

                Item {
                    width: parent.width
                    height: 12

                    function fmtSec(sec) {
                        var s = Math.max(0, Math.floor(sec))
                        var m = Math.floor(s / 60)
                        var r = s % 60
                        return m + ":" + (r < 10 ? "0" : "") + r
                    }

                    Text {
                        anchors.left: parent.left
                        text: parent.fmtSec(root.playbackTime)
                        color: "#B8AFB9"
                        font.family: root.fontFamily
                        font.pixelSize: 9
                        font.letterSpacing: 0.6
                    }

                    Text {
                        anchors.right: parent.right
                        text: root.trackDuration > 0 ? parent.fmtSec(root.trackDuration) : "--:--"
                        color: "#8E8590"
                        font.family: root.fontFamily
                        font.pixelSize: 9
                        font.letterSpacing: 0.6
                    }
                }
            }

            // Subtle breathing acoustic ring around the vinyl platter
            Rectangle {
                anchors.centerIn: vinylDisc
                width: vinylDisc.width + 10 + (6 * leftMusicStrip.ambientPulse)
                height: width
                radius: width / 2
                color: "transparent"
                border.color: "#D9B08C"
                border.width: 1
                opacity: (root.isPlaying && !root.daemonPaused) ? (0.28 * (1.0 - leftMusicStrip.ambientPulse)) : 0.0
            }

            // Bottom Anchor (Cleared above taskbar): Clean Spinning Vinyl Record
            Item {
                id: vinylDisc
                width: Math.min(parent.width * 0.72, 118)
                height: width
                anchors.horizontalCenter: parent.horizontalCenter
                anchors.bottom: parent.bottom
                anchors.bottomMargin: bgContainer.bottomSafeMargin

                Rectangle {
                    anchors.fill: parent
                    radius: width / 2
                    color: "#0D0F14"
                    border.color: "#2C313D"
                    border.width: 1.5

                    Rectangle {
                        anchors.fill: parent
                        anchors.margins: 10
                        radius: width / 2
                        color: "transparent"
                        border.color: "#1F242E"
                        border.width: 1
                    }
                    Rectangle {
                        anchors.fill: parent
                        anchors.margins: 20
                        radius: width / 2
                        color: "transparent"
                        border.color: "#1F242E"
                        border.width: 1
                    }
                    Rectangle {
                        anchors.fill: parent
                        anchors.margins: 29
                        radius: width / 2
                        color: "transparent"
                        border.color: "#1F242E"
                        border.width: 1
                    }

                    // Specular sheen marker so spin speed is visible
                    Rectangle {
                        width: 4
                        height: 4
                        radius: 2
                        x: parent.width * 0.24
                        y: parent.height * 0.24
                        color: "#55D9B08C"
                    }

                    // Clean solid dusty-rose / warm-amber center label
                    Rectangle {
                        width: parent.width * 0.34
                        height: width
                        radius: width / 2
                        anchors.centerIn: parent
                        color: "#B68D7E"
                        border.color: "#8C695C"
                        border.width: 1

                        Rectangle {
                            width: 7
                            height: 7
                            radius: 3.5
                            anchors.centerIn: parent
                            color: "#0D0F14"
                        }
                    }
                }

                RotationAnimator {
                    target: vinylDisc
                    from: 0
                    to: 360
                    duration: 5200
                    loops: Animation.Infinite
                    running: root.isPlaying && !root.daemonPaused
                }
            }
        }

        // 4. RIGHT FROSTED STRIP: 4 Glassmorphic Practical Widgets (Cleared above taskbar)
        Item {
            id: rightWidgetStrip
            visible: !bgContainer.isPrivacy && bgContainer.centerLeftX > 40
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.bottom: parent.bottom
            width: Math.max(0, bgContainer.centerLeftX)

            property real cpuPercent: 18
            property real ramPercent: 45
            property int pomoSeconds: 25 * 60
            property bool pomoRunning: false
            property date nowTime: new Date()

            Timer {
                interval: 1000
                repeat: true
                running: rightWidgetStrip.visible
                onTriggered: {
                    rightWidgetStrip.nowTime = new Date()
                    if (rightWidgetStrip.pomoRunning && rightWidgetStrip.pomoSeconds > 0) {
                        rightWidgetStrip.pomoSeconds -= 1
                    }
                }
            }

            Plasma5Support.DataSource {
                id: sysTelemetrySource
                engine: "executable"
                connectedSources: rightWidgetStrip.visible ? ["awk '/MemTotal/{t=$2}/MemAvailable/{a=$2}END{printf \"%.0f\", (t-a)/t*100}' /proc/meminfo && grep 'cpu ' /proc/stat | awk '{printf \" %.0f\", ($2+$4)*100/($2+$4+$5)}'"] : []
                interval: 2500
                onNewData: function(sourceName, data) {
                    var out = String(data["stdout"] || "").trim().split(/\s+/)
                    if (out.length >= 2) {
                        rightWidgetStrip.ramPercent = Math.max(1, Math.min(100, Number(out[0]) || 45))
                        rightWidgetStrip.cpuPercent = Math.max(1, Math.min(100, Number(out[1]) || 18))
                    }
                }
            }

            Column {
                anchors.fill: parent
                anchors.topMargin: 22
                anchors.bottomMargin: bgContainer.bottomSafeMargin
                anchors.leftMargin: 10
                anchors.rightMargin: 10
                spacing: Math.max(10, (height - 4 * cardSize) / 3)

                readonly property real cardSize: Math.min(width, 124)

                // Card 1: Digital Clock & Date
                Rectangle {
                    width: parent.cardSize
                    height: parent.cardSize
                    anchors.horizontalCenter: parent.horizontalCenter
                    radius: 16
                    color: "#28FFFFFF"
                    border.color: "#44FFFFFF"
                    border.width: 1

                    Column {
                        anchors.centerIn: parent
                        spacing: 4

                        Text {
                            anchors.horizontalCenter: parent.horizontalCenter
                            text: Qt.formatTime(rightWidgetStrip.nowTime, "hh:mm")
                            color: "#1E1D24"
                            font.family: root.fontFamily
                            font.pixelSize: 26
                            font.weight: Font.Bold
                        }

                        Text {
                            anchors.horizontalCenter: parent.horizontalCenter
                            text: Qt.formatDate(rightWidgetStrip.nowTime, "ddd MMM dd").toUpperCase()
                            color: "#433F4A"
                            font.family: root.fontFamily
                            font.pixelSize: 9
                            font.weight: Font.Medium
                            font.letterSpacing: 1.0
                        }
                    }
                }

                // Card 2: Audio Spectrum & Playback State
                Rectangle {
                    width: parent.cardSize
                    height: parent.cardSize
                    anchors.horizontalCenter: parent.horizontalCenter
                    radius: 16
                    color: "#28FFFFFF"
                    border.color: "#44FFFFFF"
                    border.width: 1

                    Column {
                        anchors.centerIn: parent
                        spacing: 10

                        Row {
                            anchors.horizontalCenter: parent.horizontalCenter
                            spacing: 3
                            height: 24

                            Repeater {
                                model: [0.45, 0.85, 0.60, 1.0, 0.72, 0.92, 0.50, 0.78, 0.40]
                                delegate: Rectangle {
                                    required property real modelData
                                    required property int index
                                    width: 3
                                    height: (root.isPlaying && !root.daemonPaused) ? (8 + 16 * modelData) : 6
                                    radius: 1.5
                                    anchors.verticalCenter: parent.verticalCenter
                                    color: "#3A3542"

                                    Behavior on height {
                                        NumberAnimation { duration: 300 + index * 45 }
                                    }
                                }
                            }
                        }

                        Rectangle {
                            width: 24
                            height: 24
                            radius: 12
                            anchors.horizontalCenter: parent.horizontalCenter
                            color: "#4A4352"

                            Text {
                                anchors.centerIn: parent
                                text: (root.isPlaying && !root.daemonPaused) ? "❚❚" : "▶"
                                color: "#F5F2F6"
                                font.pixelSize: 9
                            }
                        }

                        Rectangle {
                            width: parent.parent.width * 0.68
                            height: 3
                            radius: 1.5
                            anchors.horizontalCenter: parent.horizontalCenter
                            color: "#281E1D24"

                            readonly property real pct: root.trackDuration > 0 ? Math.max(0, Math.min(1, root.playbackTime / root.trackDuration)) : 0.0

                            Rectangle {
                                width: parent.width * parent.pct
                                height: parent.height
                                radius: 1.5
                                color: "#8C6D62"
                            }
                        }
                    }
                }

                // Card 3: Interactive 25:00 Pomodoro Focus Ring
                Rectangle {
                    width: parent.cardSize
                    height: parent.cardSize
                    anchors.horizontalCenter: parent.horizontalCenter
                    radius: 16
                    color: "#28FFFFFF"
                    border.color: "#44FFFFFF"
                    border.width: 1

                    Canvas {
                        id: pomoCanvas
                        anchors.fill: parent
                        anchors.margins: 12
                        property real ratio: rightWidgetStrip.pomoSeconds / (25 * 60)
                        onRatioChanged: requestPaint()
                        onPaint: {
                            var ctx = getContext("2d")
                            ctx.clearRect(0, 0, width, height)
                            var cx = width / 2, cy = height / 2
                            var r = Math.min(cx, cy) - 4
                            ctx.lineWidth = 4
                            ctx.strokeStyle = "rgba(30, 29, 36, 0.14)"
                            ctx.beginPath()
                            ctx.arc(cx, cy, r, 0, Math.PI * 2)
                            ctx.stroke()

                            ctx.strokeStyle = "#B6826C"
                            ctx.lineCap = "round"
                            ctx.beginPath()
                            ctx.arc(cx, cy, r, -Math.PI / 2, -Math.PI / 2 + (Math.PI * 2 * ratio))
                            ctx.stroke()
                        }
                    }

                    Column {
                        anchors.centerIn: parent
                        spacing: 1

                        Text {
                            anchors.horizontalCenter: parent.horizontalCenter
                            readonly property int mins: Math.floor(rightWidgetStrip.pomoSeconds / 60)
                            readonly property int secs: rightWidgetStrip.pomoSeconds % 60
                            text: (mins < 10 ? "0" : "") + mins + ":" + (secs < 10 ? "0" : "") + secs
                            color: "#1E1D24"
                            font.family: root.fontFamily
                            font.pixelSize: 15
                            font.weight: Font.Bold
                        }

                        Text {
                            anchors.horizontalCenter: parent.horizontalCenter
                            text: rightWidgetStrip.pomoRunning ? "ACTIVE" : "FOCUS"
                            color: "#4B4652"
                            font.family: root.fontFamily
                            font.pixelSize: 8
                            font.letterSpacing: 1.1
                        }
                    }

                    MouseArea {
                        anchors.fill: parent
                        onClicked: rightWidgetStrip.pomoRunning = !rightWidgetStrip.pomoRunning
                        onDoubleClicked: {
                            rightWidgetStrip.pomoRunning = false
                            rightWidgetStrip.pomoSeconds = 25 * 60
                        }
                    }
                }

                // Card 4: CPU & RAM Telemetry Gauges
                Rectangle {
                    width: parent.cardSize
                    height: parent.cardSize
                    anchors.horizontalCenter: parent.horizontalCenter
                    radius: 16
                    color: "#28FFFFFF"
                    border.color: "#44FFFFFF"
                    border.width: 1

                    Row {
                        anchors.centerIn: parent
                        spacing: 8

                        Column {
                            spacing: 4
                            Text {
                                anchors.horizontalCenter: parent.horizontalCenter
                                text: "CPU"
                                color: "#3A3542"
                                font.family: root.fontFamily
                                font.pixelSize: 8
                                font.weight: Font.Bold
                            }
                            Item {
                                width: 40
                                height: 40
                                Canvas {
                                    anchors.fill: parent
                                    property real val: rightWidgetStrip.cpuPercent / 100.0
                                    onValChanged: requestPaint()
                                    onPaint: {
                                        var ctx = getContext("2d")
                                        ctx.clearRect(0, 0, width, height)
                                        var cx = width / 2, cy = height / 2, r = 16
                                        ctx.lineWidth = 3.5
                                        ctx.strokeStyle = "rgba(30, 29, 36, 0.15)"
                                        ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.stroke()
                                        ctx.strokeStyle = "#8C6D62"
                                        ctx.beginPath(); ctx.arc(cx, cy, r, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * val); ctx.stroke()
                                    }
                                }
                                Text {
                                    anchors.centerIn: parent
                                    text: rightWidgetStrip.cpuPercent + "%"
                                    color: "#1E1D24"
                                    font.family: root.fontFamily
                                    font.pixelSize: 9
                                    font.weight: Font.Bold
                                }
                            }
                        }

                        Column {
                            spacing: 4
                            Text {
                                anchors.horizontalCenter: parent.horizontalCenter
                                text: "RAM"
                                color: "#3A3542"
                                font.family: root.fontFamily
                                font.pixelSize: 8
                                font.weight: Font.Bold
                            }
                            Item {
                                width: 40
                                height: 40
                                Canvas {
                                    anchors.fill: parent
                                    property real val: rightWidgetStrip.ramPercent / 100.0
                                    onValChanged: requestPaint()
                                    onPaint: {
                                        var ctx = getContext("2d")
                                        ctx.clearRect(0, 0, width, height)
                                        var cx = width / 2, cy = height / 2, r = 16
                                        ctx.lineWidth = 3.5
                                        ctx.strokeStyle = "rgba(30, 29, 36, 0.15)"
                                        ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.stroke()
                                        ctx.strokeStyle = "#6F5B6E"
                                        ctx.beginPath(); ctx.arc(cx, cy, r, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * val); ctx.stroke()
                                    }
                                }
                                Text {
                                    anchors.centerIn: parent
                                    text: rightWidgetStrip.ramPercent + "%"
                                    color: "#1E1D24"
                                    font.family: root.fontFamily
                                    font.pixelSize: 9
                                    font.weight: Font.Bold
                                }
                            }
                        }
                    }
                }
            }
        }

        // Privacy dim overlay
        Rectangle {
            anchors.fill: parent
            color: "#090d16"
            opacity: bgContainer.isPrivacy ? 0.96 : 0.0
        }
    }

    Item {
        id: lyricColumnContainer
        visible: !root.privacyMode && (root.useABCDFixture || (root.lines && root.lines.length > 0))
        x: parent.width * 0.535
        y: parent.height * 0.02
        width: parent.width * 0.365
        height: parent.height * 0.52
        clip: true

        transform: Rotation {
            origin.x: lyricColumnContainer.width / 2
            origin.y: lyricColumnContainer.height / 2
            angle: -6
        }

        TextMetrics {
            id: measurer
            font.family: root.fontFamily
            font.weight: root.fontWeightVal
            font.letterSpacing: -0.6
            font.hintingPreference: Font.PreferNoHinting
        }

        property var _scaleCache: ({})
        property int _scaleCacheCount: 0

        function fitSingleLineScale(rawText, basePx, usableW) {
            if (!rawText) return 1.0
            var key = basePx + "|" + Math.round(usableW) + "|" + rawText
            if (_scaleCache[key] !== undefined) {
                return _scaleCache[key]
            }
            measurer.font.pixelSize = basePx
            measurer.text = rawText
            var sc = (measurer.width <= usableW || measurer.width <= 0) ? 1.0 : Math.max(0.30, usableW / measurer.width)
            if (_scaleCacheCount > 96) {
                _scaleCache = ({})
                _scaleCacheCount = 0
            }
            _scaleCache[key] = sc
            _scaleCacheCount += 1
            return sc
        }

        function computeLayoutForAnchor(a) {
            var items = []
            var usableW = lyricColumnContainer.width * 0.94
            var slotData = []

            for (var slot = 0; slot < 13; slot++) {
                var k = slot - 6
                var absK = Math.min(6, Math.abs(k))
                var basePx = root.sizeLadder[absK]
                var lyricIdx = a + k
                var rawText = root.useABCDFixture
                    ? "ABCD ABCD ABCD ABCD ABCD ABCD"
                    : (lyricIdx >= 0 && lyricIdx < root.lines.length ? String(root.lines[lyricIdx].text || "").replace(/\s*\n+\s*/g, " ") : "")
                var fitScale = fitSingleLineScale(rawText, basePx, usableW)
                var effectivePx = basePx * fitScale
                slotData.push({
                    text: rawText,
                    effectivePx: effectivePx,
                    basePx: basePx,
                    valid: (lyricIdx >= 0 && lyricIdx < root.lines.length) || root.useABCDFixture
                })
            }

            var heights = []
            for (var s = 0; s < 13; s++) {
                heights.push(1.24 * slotData[s].effectivePx)
            }

            var yCenter = root.height * 0.275 - lyricColumnContainer.y
            var centerYs = new Array(13)
            centerYs[6] = yCenter

            var curY = yCenter
            for (var kd = 0; kd < 6; kd++) {
                var slotK = 6 + kd
                var slotNext = 6 + kd + 1
                var gap = 0.42 * Math.min(slotData[slotK].effectivePx, slotData[slotNext].effectivePx)
                curY += (heights[slotK] / 2) + gap + (heights[slotNext] / 2)
                centerYs[slotNext] = curY
            }

            curY = yCenter
            for (var ku = 0; ku > -6; ku--) {
                var slotKu = 6 + ku
                var slotPrev = 6 + ku - 1
                var gapU = 0.42 * Math.min(slotData[slotKu].effectivePx, slotData[slotPrev].effectivePx)
                curY -= (heights[slotKu] / 2) + gapU + (heights[slotPrev] / 2)
                centerYs[slotPrev] = curY
            }

            for (var idx = 0; idx < 13; idx++) {
                var ki = idx - 6
                var absKi = Math.min(6, Math.abs(ki))
                items.push({
                    y: centerYs[idx] - (heights[idx] / 2),
                    effectivePx: slotData[idx].effectivePx,
                    opacity: root.opacityLadder[absKi],
                    text: slotData[idx].text,
                    valid: slotData[idx].valid
                })
            }
            return items
        }

        function updateLayout() {
            if (root.lyricMode === "plain") {
                var usablePlainW = lyricColumnContainer.width * 0.94
                for (var i = 0; i < lineRepeater.count; i++) {
                    var item = lineRepeater.itemAt(i) as LyricLineText
                    if (!item) continue
                    var txt = (i < root.lines.length) ? String(root.lines[i].text || "").replace(/\s*\n+\s*/g, " ") : ""
                    var sc = fitSingleLineScale(txt, 17, usablePlainW)
                    item.textVal = txt
                    item.validVal = (i < root.lines.length)
                    item.scaleVal = (17 * sc) / 42.0
                    item.opacityVal = item.validVal ? 0.85 : 0.0
                    item.y = i * 28
                }
                return
            }

            var a0 = (root.previewProgress >= 0.0) ? Math.max(0, root.activeIndex - 1) : root.oldActiveIndex
            var a1 = root.activeIndex
            var p = (root.previewProgress >= 0.0) ? root.previewProgress : root.scrollProgress
            var delta = a1 - a0

            var L0 = computeLayoutForAnchor(a0)
            var L1 = computeLayoutForAnchor(a1)

            for (var j = 0; j < lineRepeater.count; j++) {
                var rItem = lineRepeater.itemAt(j) as LyricLineText
                if (!rItem) continue

                var src = L0[j]
                var targetSlot = j - delta
                var dstY = src.y
                var dstPx = src.effectivePx
                var dstOp = 0.0

                if (targetSlot >= 0 && targetSlot < 13) {
                    dstY = L1[targetSlot].y
                    dstPx = L1[targetSlot].effectivePx
                    dstOp = L1[targetSlot].opacity
                } else if (targetSlot < 0) {
                    dstY = L1[0].y - (Math.abs(targetSlot) * 28)
                    dstPx = L1[0].effectivePx
                    dstOp = 0.0
                } else {
                    dstY = L1[12].y + ((targetSlot - 12) * 28)
                    dstPx = L1[12].effectivePx
                    dstOp = 0.0
                }

                rItem.textVal = src.text
                rItem.validVal = src.valid
                rItem.y = src.y + (dstY - src.y) * p
                var curPx = src.effectivePx + (dstPx - src.effectivePx) * p
                rItem.scaleVal = curPx / 42.0
                rItem.opacityVal = src.opacity + (dstOp - src.opacity) * p
            }
        }

        component LyricLineText: Text {
            property real scaleVal: 0.4
            property real opacityVal: 0.0
            property string textVal: ""
            property bool validVal: false

            anchors.horizontalCenter: parent ? parent.horizontalCenter : undefined
            y: 0
            text: textVal
            color: root.textColor
            renderType: Text.QtRendering
            antialiasing: true
            smooth: true
            font.family: root.fontFamily
            font.pixelSize: 42
            font.weight: root.fontWeightVal
            font.letterSpacing: -1.05
            font.hintingPreference: Font.PreferNoHinting
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.NoWrap
            maximumLineCount: 1
            elide: Text.ElideNone
            transformOrigin: Item.Center
            scale: scaleVal
            opacity: validVal ? opacityVal : 0.0
        }

        Repeater {
            id: lineRepeater
            model: 13
            delegate: LyricLineText {}
        }

        Component.onCompleted: updateLayout()
    }

    Rectangle {
        visible: root.debugOverlay
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.margins: 16
        width: 190
        height: 50
        color: "#cc000000"
        radius: 6
        border.color: "#33ffffff"
        border.width: 1
        Column {
            anchors.centerIn: parent
            spacing: 2
            Text {
                text: "WS: " + (root.wsConnected ? "connected" : "disconnected")
                color: root.wsConnected ? "#4ade80" : "#f87171"
                font.pixelSize: 11
                font.bold: true
            }
            Text {
                text: "lines: " + (root.lines ? root.lines.length : 0)
                color: "#e2e8f0"
                font.pixelSize: 10
            }
        }
    }
}
