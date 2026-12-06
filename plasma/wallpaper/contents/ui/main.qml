/*
- LyricalWallpaper live synced-lyrics wallpaper (Cohesive Triptych Edition)
- License: GPL-3.0-or-later
 */
pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Window
import QtQuick.Effects
import QtCore
import org.kde.plasma.plasmoid
import org.kde.ksysguard.sensors as Sensors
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

    // Privacy Shoji Gate transition state (1.0 = closed privacy gate, 0.0 = open live view)
    readonly property bool privacyActive: root.privacyMode || root.wallpaperState === "PRIVACY"
    property real gateProgress: privacyActive ? 1.0 : 0.0
    readonly property string privacyGateImage: StandardPaths.writableLocation(StandardPaths.GenericCacheLocation) + "/lyricwall/privacy_gate.jpg" + (runtimeSettings.imageRev > 1 ? ("?v=" + runtimeSettings.imageRev) : "")

    onPrivacyActiveChanged: {
        gateAnim.stop()
        gateAnim.to = root.privacyActive ? 1.0 : 0.0
        gateAnim.easing.type = root.privacyActive ? Easing.InOutCubic : Easing.OutQuart
        gateAnim.start()
        if (!root.privacyActive) {
            root.playbackTime = root.serverPosition
            root.localTrackPosition = root.serverPosition
            lyricColumnContainer.updateLayout()
        }
    }

    NumberAnimation {
        id: gateAnim
        target: root
        property: "gateProgress"
        duration: 850
    }

    // Sync & priority timestamps to prevent duplicate commands when clicking taskbar + wallpaper together
    property double lastCommandEpoch: 0
    property double lastRemoteStateEpoch: 0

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

    function sendPlayerAction(action) {
        var now = Date.now()
        // Priority & debounce guard: ignore duplicate trigger within 450ms
        if (now - root.lastCommandEpoch < 450) return
        if (action === "toggle" && (now - root.lastRemoteStateEpoch < 450)) return
        root.lastCommandEpoch = now

        var endpoint = action
        if (action === "toggle") {
            endpoint = (root.isPlaying && !root.daemonPaused) ? "pause" : "resume"
        }

        // Immediate optimistic state update for crisp response; WebSocket snapshot confirms truth
        if (endpoint === "pause") {
            root.daemonPaused = true
        } else if (endpoint === "resume") {
            root.isPlaying = true
            root.daemonPaused = false
        }

        var xhr = new XMLHttpRequest()
        var port = root.wsPort > 0 ? root.wsPort : 8765
        xhr.open("POST", "http://127.0.0.1:" + port + "/v1/player/" + endpoint)
        if (root.wsToken !== "") {
            xhr.setRequestHeader("Authorization", "Bearer " + root.wsToken)
            xhr.setRequestHeader("X-LyricalWallpaper-Token", root.wsToken)
        }
        xhr.send()
    }

    Settings {
        id: runtimeSettings
        location: StandardPaths.writableLocation(StandardPaths.RuntimeLocation) + "/lyricwall/runtime.ini"
        property string token: ""
        property int wsPort: 8765
        property string wallpaperImage: "/home/anubhav/Pictures/Camera/white border.png"
        property int imageRev: 1
    }

    Settings {
        id: noteStorage
        category: "LyricalWallpaperStickyNote"
        property string noteText: ""
    }

    WebSocket {
        id: wsClient
        url: root.wsToken !== "" ? ("ws://127.0.0.1:" + root.wsPort + "/?token=" + root.wsToken) : ""
        active: root.wsToken !== ""
        onTextMessageReceived: function(message) {
            try {
                var data = JSON.parse(message)
                var prevPlay = root.isPlaying
                var prevPause = root.daemonPaused

                if (data.image_rev !== undefined) {
                    runtimeSettings.imageRev = Number(data.image_rev)
                }
                if (data.privacy_mode !== undefined) {
                    var prevPrivacy = root.privacyMode
                    root.privacyMode = Boolean(data.privacy_mode)
                    if (prevPrivacy && !root.privacyMode) {
                        root.playbackTime = root.serverPosition
                        root.localTrackPosition = root.serverPosition
                        lyricColumnContainer.updateLayout()
                    }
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
                    if (!root.privacyMode && (linesChanged || Math.abs(root.localTrackPosition - root.serverPosition) > 0.45)) {
                        root.localTrackPosition = root.serverPosition
                        root.playbackTime = root.serverPosition
                    }
                } else if (data.position !== undefined) {
                    root.serverPosition = data.position
                    if (!root.privacyMode && (linesChanged || Math.abs(root.localTrackPosition - root.serverPosition) > 0.45)) {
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
                if (prevPlay !== root.isPlaying || prevPause !== root.daemonPaused) {
                    root.lastRemoteStateEpoch = Date.now()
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
        interval: 250
        repeat: true
        running: (Window.window ? Window.window.active : true) && root.visible && !root.privacyActive && root.wsConnected && root.isPlaying && !root.daemonPaused && root.lyricMode === "synced" && root.testModeVariant === "" && root.previewProgress < 0.0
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

    property int activeIndex: 0
    property int oldActiveIndex: root.testModeVariant === "transition" ? 4 : 0

    function syncIndicesFromPlayback() {
        var nextIdx = getActiveIndex()
        if (nextIdx !== root.activeIndex) {
            root.oldActiveIndex = root.activeIndex
            root.activeIndex = nextIdx
        }
        var nextPos = getExactLinePos()
        if (Math.abs(nextPos - root.exactLinePos) >= 0.002) {
            root.exactLinePos = nextPos
            if (root.previewProgress < 0.0) {
                root.scrollProgress = root.exactLinePos - Math.floor(root.exactLinePos)
            }
        }
    }

    function lineStartSec(idx) {
        if (!root.lines || root.lines.length === 0) return 0.0
        var clamped = Math.max(0, Math.min(root.lines.length - 1, idx))
        var ln = root.lines[clamped]
        return (ln.t !== undefined) ? Number(ln.t) : (Number(ln.time_ms || 0) / 1000.0)
    }

    function getExactLinePos() {
        if (root.testModeVariant === "start_settled") return 0.0
        if (root.testModeVariant === "end_settled") return Math.max(0.0, root.lines.length - 1)
        if (root.testModeVariant === "transition") return 4.5
        if (!root.lines || root.lines.length === 0) return 0.0
        if (root.lines.length === 1) return 0.0

        var t = root.playbackTime
        var idx = root.activeIndex
        var n = root.lines.length
        if (idx >= n - 1) return n - 1

        var t0 = lineStartSec(idx)
        var t1 = lineStartSec(idx + 1)
        if (t1 <= t0 + 0.05) return idx

        var rawU = (t - t0) / (t1 - t0)
        var u = Math.max(0.0, Math.min(1.0, rawU))
        var easedU = u * u * (3.0 - 2.0 * u)
        return idx + easedU
    }

    property real exactLinePos: getExactLinePos()

    onPlaybackTimeChanged: {
        if (root.privacyActive || !root.visible) return
        if (!root.lines || root.lines.length === 0) return
        var prevPos = root.exactLinePos
        var prevIdx = root.activeIndex
        syncIndicesFromPlayback()
        if (root.previewProgress < 0.0 && (Math.abs(root.exactLinePos - prevPos) >= 0.002 || root.activeIndex !== prevIdx)) {
            lyricColumnContainer.updateLayout()
        }
    }

    onLinesChanged: {
        root.oldActiveIndex = 0
        root.activeIndex = 0
        root.exactLinePos = getExactLinePos()
        if (!root.privacyActive && root.visible) {
            lyricColumnContainer.updateLayout()
        }
    }

    onScrollProgressChanged: lyricColumnContainer.updateLayout()
    onPreviewProgressChanged: lyricColumnContainer.updateLayout()

    // Main Background Container with Ambient Color-Sampled Frosted Pillarbox
    Rectangle {
        id: bgContainer
        anchors.fill: parent
        color: "#0e121c"

        readonly property bool isPrivacy: root.privacyActive
        readonly property bool liveSceneVisible: root.gateProgress < 0.999
        readonly property bool isDefaultBorderImg: runtimeSettings.wallpaperImage.toLowerCase().indexOf("white border") !== -1
        readonly property string imgSource: {
            if (isPrivacy || runtimeSettings.wallpaperImage === "") return ""
            var base = isDefaultBorderImg ? (StandardPaths.writableLocation(StandardPaths.GenericCacheLocation) + "/lyricwall/center_clean.png") : ("file://" + runtimeSettings.wallpaperImage)
            return base + (runtimeSettings.imageRev > 1 ? ("?v=" + runtimeSettings.imageRev) : "")
        }
        readonly property real bottomSafeMargin: 62
        readonly property real sideStripWidth: Math.round(width * 0.076)
        readonly property real centerWidth: width - (sideStripWidth * 2)

        // 1. Blurred ambient backdrop sampled from the clean borderless bedroom photo
        Image {
            id: ambientSource
            cache: true
            anchors.fill: parent
            source: bgContainer.imgSource
            fillMode: Image.PreserveAspectCrop
            visible: false
        }

        MultiEffect {
            anchors.fill: parent
            source: ambientSource
            visible: !root.privacyActive && bgContainer.liveSceneVisible && ambientSource.status === Image.Ready
            blurEnabled: true
            blur: 1.0
            blurMax: 64
            autoPaddingEnabled: false
            saturation: -0.20
            brightness: -0.14
        }

        // Subtle nocturnal indigo/taupe atmospheric wash over the side pillarboxes
        Rectangle {
            anchors.fill: parent
            visible: bgContainer.liveSceneVisible
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0.00; color: "#55182238" }
                GradientStop { position: 0.08; color: "#22182238" }
                GradientStop { position: 0.92; color: "#189C857A" }
                GradientStop { position: 1.00; color: "#389C857A" }
            }
        }

        // 2. Sharp, 100% border-free central bedroom photo at original sleek ratio
        Image {
            id: wallpaperImage
            cache: true
            x: bgContainer.sideStripWidth
            y: 0
            width: bgContainer.centerWidth
            height: parent.height
            source: bgContainer.imgSource
            fillMode: Image.PreserveAspectCrop
            smooth: true
            visible: bgContainer.liveSceneVisible
        }

        // Crisp 1px translucent hairline borders separating center photo from frosted side panels
        Rectangle {
            visible: bgContainer.liveSceneVisible
            x: bgContainer.sideStripWidth
            y: 0
            width: 1
            height: parent.height
            color: "#38ffffff"
        }

        Rectangle {
            visible: bgContainer.liveSceneVisible
            x: bgContainer.sideStripWidth + bgContainer.centerWidth - 1
            y: 0
            width: 1
            height: parent.height
            color: "#38ffffff"
        }

        // 3. LEFT FROSTED STRIP: Big Kinetic Editorial Song/Artist Typography + Acoustic Vinyl
        Item {
            id: leftMusicStrip
            visible: bgContainer.liveSceneVisible
            anchors.left: parent.left
            anchors.top: parent.top
            anchors.bottom: parent.bottom
            width: bgContainer.sideStripWidth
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
                running: (Window.window ? Window.window.active : true) && root.visible && !root.privacyActive && leftMusicStrip.visible && root.isPlaying && !root.daemonPaused
                loops: Animation.Infinite
                NumberAnimation { from: 0.0; to: 1.0; duration: 2200; easing.type: Easing.InOutSine }
                NumberAnimation { from: 1.0; to: 0.0; duration: 2200; easing.type: Easing.InOutSine }
            }

            Rectangle {
                width: parent.width * 1.5
                height: parent.height * 0.54
                anchors.horizontalCenter: parent.horizontalCenter
                anchors.top: parent.top
                anchors.topMargin: parent.height * 0.06
                radius: width / 2
                opacity: (root.isPlaying && !root.daemonPaused) ? (0.15 + 0.10 * leftMusicStrip.ambientPulse) : 0.08
                gradient: Gradient {
                    GradientStop { position: 0.0; color: "#D9B08C" }
                    GradientStop { position: 0.55; color: "#4D182238" }
                    GradientStop { position: 1.0; color: "transparent" }
                }
            }

            Item {
                id: editorialTypographyStage
                anchors.top: parent.top
                anchors.topMargin: 24
                anchors.bottom: progressBlock.top
                anchors.bottomMargin: 16
                anchors.left: parent.left
                anchors.right: parent.right

                Rectangle {
                    width: 2
                    height: parent.height * (0.25 + 0.55 * leftMusicStrip.entranceProgress)
                    anchors.left: parent.left
                    anchors.leftMargin: 12
                    anchors.verticalCenter: parent.verticalCenter
                    radius: 1
                    color: "#66D9B08C"
                }

                Item {
                    id: verticalTitleWrapper
                    width: editorialTypographyStage.height
                    height: editorialTypographyStage.width * 0.52
                    anchors.centerIn: parent
                    anchors.horizontalCenterOffset: -6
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
                        font.pixelSize: 28
                        fontSizeMode: Text.Fit
                        minimumPixelSize: 15
                        font.weight: Font.Bold
                        font.letterSpacing: 1.4
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                        elide: Text.ElideRight
                        maximumLineCount: 1
                    }
                }

                Item {
                    id: verticalArtistWrapper
                    width: editorialTypographyStage.height * 0.88
                    height: 18
                    anchors.centerIn: parent
                    anchors.horizontalCenterOffset: 20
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
                        font.pixelSize: 10
                        font.weight: Font.SemiBold
                        font.letterSpacing: 2.0
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                        elide: Text.ElideRight
                        maximumLineCount: 1
                    }
                }
            }

            Column {
                id: progressBlock
                anchors.bottom: vinylDisc.top
                anchors.bottomMargin: 16
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.leftMargin: 12
                anchors.rightMargin: 12
                spacing: 5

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
                    height: 11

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
                        font.pixelSize: 8
                        font.letterSpacing: 0.5
                    }

                    Text {
                        anchors.right: parent.right
                        text: root.trackDuration > 0 ? parent.fmtSec(root.trackDuration) : "--:--"
                        color: "#8E8590"
                        font.family: root.fontFamily
                        font.pixelSize: 8
                        font.letterSpacing: 0.5
                    }
                }
            }

            Rectangle {
                anchors.centerIn: vinylDisc
                width: vinylDisc.width + 8 + (5 * leftMusicStrip.ambientPulse)
                height: width
                radius: width / 2
                color: "transparent"
                border.color: "#D9B08C"
                border.width: 1
                opacity: (root.isPlaying && !root.daemonPaused) ? (0.28 * (1.0 - leftMusicStrip.ambientPulse)) : 0.0
            }

            Item {
                id: vinylDisc
                width: Math.min(parent.width * 0.74, 104)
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
                        anchors.margins: 9
                        radius: width / 2
                        color: "transparent"
                        border.color: "#1F242E"
                        border.width: 1
                    }
                    Rectangle {
                        anchors.fill: parent
                        anchors.margins: 18
                        radius: width / 2
                        color: "transparent"
                        border.color: "#1F242E"
                        border.width: 1
                    }
                    Rectangle {
                        anchors.fill: parent
                        anchors.margins: 26
                        radius: width / 2
                        color: "transparent"
                        border.color: "#1F242E"
                        border.width: 1
                    }

                    Rectangle {
                        width: 3.5
                        height: 3.5
                        radius: 1.75
                        x: parent.width * 0.24
                        y: parent.height * 0.24
                        color: "#55D9B08C"
                    }

                    Rectangle {
                        width: parent.width * 0.35
                        height: width
                        radius: width / 2
                        anchors.centerIn: parent
                        color: "#B68D7E"
                        border.color: "#8C695C"
                        border.width: 1

                        Rectangle {
                            width: 6
                            height: 6
                            radius: 3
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
                    running: (Window.window ? Window.window.active : true) && root.visible && !root.privacyActive && root.isPlaying && !root.daemonPaused
                }
            }
        }

        // 5. Two-Panel Sliding Shoji Gate (Static single-layer when closed; hidden when open)
        Item {
            id: privacyShojiGate
            anchors.fill: parent
            visible: root.gateProgress > 0.001
            clip: true
            z: 20

            readonly property real splitRatio: 0.502
            readonly property real leftDoorW: width * splitRatio
            readonly property real rightDoorW: width - leftDoorW

            // Left Sliding Shoji Screen Half
            Item {
                id: leftShojiDoor
                x: -width * (1.0 - root.gateProgress)
                y: 0
                width: privacyShojiGate.leftDoorW
                height: parent.height
                clip: true

                Image {
                    x: 0
                    y: 0
                    width: privacyShojiGate.width
                    height: privacyShojiGate.height
                    source: root.privacyGateImage
                    cache: true
                    fillMode: Image.PreserveAspectCrop
                    asynchronous: true
                    smooth: true
                }

                // Subtle inner wooden edge shadow during motion
                Rectangle {
                    visible: root.gateProgress < 0.999
                    anchors.right: parent.right
                    anchors.top: parent.top
                    anchors.bottom: parent.bottom
                    width: 10
                    gradient: Gradient {
                        orientation: Gradient.Horizontal
                        GradientStop { position: 0.0; color: "transparent" }
                        GradientStop { position: 1.0; color: "#88000000" }
                    }
                }
            }

            // Right Sliding Shoji Screen Half
            Item {
                id: rightShojiDoor
                x: privacyShojiGate.leftDoorW + (width * (1.0 - root.gateProgress))
                y: 0
                width: privacyShojiGate.rightDoorW
                height: parent.height
                clip: true

                Image {
                    x: -privacyShojiGate.leftDoorW
                    y: 0
                    width: privacyShojiGate.width
                    height: privacyShojiGate.height
                    source: root.privacyGateImage
                    cache: true
                    fillMode: Image.PreserveAspectCrop
                    asynchronous: true
                    smooth: true
                }

                // Subtle inner wooden edge shadow during motion
                Rectangle {
                    visible: root.gateProgress < 0.999
                    anchors.left: parent.left
                    anchors.top: parent.top
                    anchors.bottom: parent.bottom
                    width: 10
                    gradient: Gradient {
                        orientation: Gradient.Horizontal
                        GradientStop { position: 0.0; color: "#88000000" }
                        GradientStop { position: 1.0; color: "transparent" }
                    }
                }
            }
        }
    }

    Item {
        id: lyricColumnContainer
        visible: (root.gateProgress < 0.999) && (root.useABCDFixture || (root.lines && root.lines.length > 0))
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

        property real lastLayoutKey: -999999.0
        property string lastLayoutMode: ""

        function updateLayout() {
            var key = (root.previewProgress >= 0.0) ? (root.previewProgress + 100.0) : root.exactLinePos
            if (root.lyricMode === lastLayoutMode && Math.abs(key - lastLayoutKey) < 0.0005) {
                return
            }
            lastLayoutKey = key
            lastLayoutMode = root.lyricMode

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

            var pos = (root.previewProgress >= 0.0)
                ? (Math.max(0, root.activeIndex - 1) + root.previewProgress)
                : root.exactLinePos

            var anchorIdx = Math.floor(pos)
            var frac = pos - anchorIdx

            var L0 = computeLayoutForAnchor(anchorIdx)
            var L1 = computeLayoutForAnchor(anchorIdx + 1)

            for (var j = 0; j < lineRepeater.count; j++) {
                var rItem = lineRepeater.itemAt(j) as LyricLineText
                if (!rItem) continue

                var s0 = L0[j]
                var s1 = L1[j]

                var raw0 = String(s0.text || "").trim()
                var raw1 = String(s1.text || "").trim()
                var gapScale0 = (s0.valid && raw0.length === 0) ? 0.35 : 1.0
                var gapScale1 = (s1.valid && raw1.length === 0) ? 0.35 : 1.0

                var curY = s0.y + (s1.y - s0.y) * frac
                var curPx = s0.effectivePx + (s1.effectivePx - s0.effectivePx) * frac
                var curOp = (s0.opacity * gapScale0) + ((s1.opacity * gapScale1) - (s0.opacity * gapScale0)) * frac

                var chosen = (frac < 0.5) ? s0 : s1
                var trimmed = String(chosen.text || "").trim()
                var stablePx = (frac < 0.5) ? s0.effectivePx : s1.effectivePx

                rItem.textVal = chosen.text
                rItem.validVal = chosen.valid && trimmed.length > 0
                rItem.y = curY
                rItem.scaleVal = stablePx / 42.0
                rItem.opacityVal = rItem.validVal ? curOp : 0.0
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
