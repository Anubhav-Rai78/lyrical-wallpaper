/*
- LyricWall live synced-lyrics wallpaper
- License: GPL-3.0-or-later
 */
pragma ComponentBehavior: Bound
import QtQuick
import QtCore
import org.kde.plasma.plasmoid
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
    property int trackGen: -1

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

    Rectangle {
        id: bgContainer
        anchors.fill: parent
        color: root.privacyMode || root.wallpaperState === "PRIVACY" ? "#090d16" : "#ffffff"

        Image {
            id: wallpaperImage
            anchors.fill: parent
            source: (root.privacyMode || root.wallpaperState === "PRIVACY" || runtimeSettings.wallpaperImage === "") ? "" : ("file://" + runtimeSettings.wallpaperImage)
            fillMode: Image.PreserveAspectCrop
        }

        Rectangle {
            anchors.fill: parent
            color: "#000000"
            opacity: root.privacyMode || root.wallpaperState === "PRIVACY" ? 0.95 : 0.0
        }
    }

    Item {
        id: leftStrip
        visible: !root.privacyMode && root.lines.length > 0
        anchors.left: parent.left
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        width: parent.width * 0.085

        Column {
            anchors.centerIn: parent
            spacing: 12
            Repeater {
                model: 8
                Rectangle {
                    required property int index
                    width: 3
                    height: root.isPlaying ? ((Math.sin(root.playbackTime * 3 + index * 0.8) + 1.2) * 16) : 8
                    color: "#0284c7"
                    opacity: 0.8
                    radius: 1.5
                }
            }
        }
    }

    Item {
        id: rightStrip
        visible: !root.privacyMode && root.lines.length > 0
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        width: parent.width * 0.085

        Column {
            anchors.centerIn: parent
            spacing: 8
            Repeater {
                model: 5
                Text {
                    required property int index
                    text: "0" + (index + 1)
                    color: index === 0 ? "#0f172a" : "#64748b"
                    font.family: root.fontFamily
                    font.pixelSize: index === 0 ? 13 : 10
                    font.weight: index === 0 ? Font.Bold : Font.Normal
                }
            }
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

                // Keep each lyric line bound to its moving slot during transition so it physically glides upward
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
