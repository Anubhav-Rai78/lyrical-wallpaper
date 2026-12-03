/*
 * LyricWall live synced-lyrics wallpaper (Phase 5 - Consistent Fixed Ladders & Balanced 2-Line Split)
 * License: GPL-3.0-or-later
 */
import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import QtWebSockets

WallpaperItem {
    id: root

    WebSocket {
        id: wsClient
        url: "ws://127.0.0.1:" + wsPort + "/?token=" + wsToken
        active: true
        onTextMessageReceived: function(message) {
            try {
                var data = JSON.parse(message)
                if (data.position !== undefined) {
                    serverPosition = data.position
                    if (Math.abs(localTrackPosition - serverPosition) > 0.5) {
                        localTrackPosition = serverPosition
                        playbackTime = serverPosition
                    }
                }
                if (data.playing !== undefined) {
                    isPlaying = data.playing
                }
                if (data.paused !== undefined) {
                    daemonPaused = data.paused
                }
                if (data.mode !== undefined) {
                    lyricMode = data.mode
                }
                wsConnected = true
                reconnectInterval = 1000
            } catch (e) {}
        }
        onStatusChanged: {
            if (status === WebSocket.Error || status === WebSocket.Closed) {
                wsConnected = false
                reconnectTimer.restart()
            } else if (status === WebSocket.Open) {
                wsConnected = true
                reconnectInterval = 1000
            }
        }
    }

    Timer {
        id: reconnectTimer
        interval: reconnectInterval
        running: false
        repeat: false
        onTriggered: {
            wsClient.active = false
            wsClient.active = true
            reconnectInterval = Math.min(15000, reconnectInterval * 2)
        }
    }

    Timer {
        id: localPosTimer
        interval: 100
        repeat: true
        running: wsConnected && isPlaying && !daemonPaused && lyricMode === "synced" && testModeVariant === "" && previewProgress < 0.0
        onTriggered: {
            localTrackPosition += 0.1
            playbackTime = localTrackPosition
        }
    }


    readonly property var fakeLyrics: [
        { t: 0.0, text: "System boot." },
        { t: 3.0, text: "Daemon active." },
        { t: 6.0, text: "Loading quantum audio resonance filters across internal network." },
        { t: 9.0, text: "Tracing velocity." },
        { t: 12.0, text: "Neon pulse echoing through the glass window." },
        { t: 15.0, text: "Silence speaks." },
        { t: 18.0, text: "Rhythm in static." },
        { t: 21.0, text: "Harder better faster stronger digital flows across matrix architecture." },
        { t: 24.0, text: "Shifting colors." },
        { t: 27.0, text: "Aethelgard whispers softly through ancient evergreen pine forest." },
        { t: 30.0, text: "Tracing stars." },
        { t: 33.0, text: "Synthetic air." },
        { t: 36.0, text: "Every single pixel aligned with deep intention and extreme focus." },
        { t: 39.0, text: "Memory flows." },
        { t: 42.0, text: "Subtle vibrations resonating in hardware core processor." },
        { t: 45.0, text: "Dancing shadows." },
        { t: 48.0, text: "Unbounded freedom within the open workspace environment." },
        { t: 51.0, text: "Translating scripts." },
        { t: 54.0, text: "Harmonizing frequency with pure emotion and melodic resonance." },
        { t: 57.0, text: "Horizon extends." },
        { t: 60.0, text: "Infinite motion." },
        { t: 63.0, text: "Quiet moments before the next build starts." },
        { t: 66.0, text: "Local intelligence." },
        { t: 69.0, text: "Anchored firmly." },
        { t: 72.0, text: "Resonant waves propagating across virtual plain." },
        { t: 75.0, text: "Patience is creation." },
        { t: 78.0, text: "Guiding light." },
        { t: 81.0, text: "Seamless transition." },
        { t: 84.0, text: "All systems operating at peak harmony today." },
        { t: 87.0, text: "Phase 5 complete." }
    ]

    property real playbackTime: 0.0
    property string wallpaperState: "LIVE"
    property bool privacyMode: false
    property string fontFamily: "Inter"
    property string textColor: "#141414"
    property bool debugOverlay: false
    property bool useABCDFixture: false
    property string testModeVariant: ""
    property real scrollProgress: 1.0
    property real previewProgress: -1.0
    property string lyricMode: "synced"
    property bool daemonPaused: false
    property bool wsConnected: false
    property int wsPort: 8765
    property string wsToken: ""
    property int reconnectInterval: 1000
    property real localTrackPosition: 0.0
    property bool isPlaying: false
    property real serverPosition: 0.0


    readonly property var sizeLadder: [42, 33, 26, 21, 17, 14, 12]
    readonly property var opacityLadder: [1.00, 0.78, 0.60, 0.45, 0.33, 0.22, 0.00]
    readonly property int fontWeightVal: 500

    Timer {
        id: lyricTimer
        interval: 100
        repeat: true
        running: scrollProgress >= 1.0 && testModeVariant === "" && previewProgress < 0.0 && lyricMode === "synced" && !daemonPaused && (!wsConnected || isPlaying)
        onTriggered: {
            playbackTime += 0.1
            if (playbackTime > 90.0) {
                playbackTime = 0.0
            }
        }
    }

    function getActiveIndex() {
        if (testModeVariant === "short_active") return 5;
        if (testModeVariant === "long_active") return 7;
        if (testModeVariant === "start_settled") return 0;
        if (testModeVariant === "end_settled") return fakeLyrics.length - 1;
        if (testModeVariant === "transition") return 5;
        var idx = 0
        for (var i = 0; i < fakeLyrics.length; i++) {
            if (playbackTime >= fakeLyrics[i].t) {
                idx = i
            } else {
                break
            }
        }
        return idx
    }

    property int activeIndex: getActiveIndex()
    property int oldActiveIndex: testModeVariant === "transition" ? 4 : activeIndex

    onActiveIndexChanged: {
        if (activeIndex !== oldActiveIndex && previewProgress < 0.0) {
            var delta = Math.abs(activeIndex - oldActiveIndex)
            anim.duration = (delta > 1) ? 250 : 380
            scrollProgress = 0.0
            anim.restart()
        }
    }

    onScrollProgressChanged: {
        lyricColumnContainer.updateLayout()
    }

    onPreviewProgressChanged: {
        lyricColumnContainer.updateLayout()
    }

    NumberAnimation {
        id: anim
        target: root
        property: "scrollProgress"
        from: 0.0
        to: 1.0
        duration: 380
        easing.type: Easing.OutCubic
        running: testModeVariant !== "transition" && previewProgress < 0.0
        onRunningChanged: {
            if (!running && previewProgress < 0.0) {
                root.oldActiveIndex = root.activeIndex
                scrollProgress = 1.0
                lyricColumnContainer.updateLayout()
            }
        }
    }

    Rectangle {
        id: bgContainer
        anchors.fill: parent
        color: root.privacyMode || wallpaperState === "PRIVACY" ? "#090d16" : "#ffffff"

        Image {
            id: wallpaperImage
            anchors.fill: parent
            source: (root.privacyMode || wallpaperState === "PRIVACY") ? "" : "file:///home/anubhav/Pictures/Camera/white border.png"
            fillMode: Image.PreserveAspectCrop
        }

        Rectangle {
            anchors.fill: parent
            color: "#000000"
            opacity: root.privacyMode || wallpaperState === "PRIVACY" ? 0.95 : 0.0
        }
    }

    Item {
        id: leftStrip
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
                    width: 3
                    height: (Math.sin(playbackTime * 3 + index * 0.8) + 1.2) * 16
                    color: "#0284c7"
                    opacity: 0.8
                    radius: 1.5
                }
            }
        }
    }

    Item {
        id: rightStrip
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
                    text: "0" + (index + 1)
                    color: index === 0 ? "#0f172a" : "#64748b"
                    font.family: fontFamily
                    font.pixelSize: index === 0 ? 13 : 10
                    font.weight: index === 0 ? Font.Bold : Font.Normal
                }
            }
        }
    }

    Item {
        id: lyricColumnContainer
        x: parent.width * 0.54
        y: parent.height * 0.02
        width: parent.width * 0.36
        height: parent.height * 0.52

        transform: Rotation {
            origin.x: lyricColumnContainer.width / 2
            origin.y: lyricColumnContainer.height / 2
            angle: -6
        }

        TextMetrics {
            id: measurer
            font.family: root.fontFamily
            font.weight: root.fontWeightVal
        }

        function formatLyricText(rawText, basePx, usableW) {
            if (!rawText) return { text: "", lineCount: 1 }
            measurer.font.pixelSize = basePx
            measurer.text = rawText
            if (measurer.width <= usableW) {
                return { text: rawText, lineCount: 1 }
            }
            var words = rawText.split(" ")
            if (words.length <= 1) return { text: rawText, lineCount: 1 }

            var bestMid = 0
            var minDiff = 999999
            var totalLen = rawText.length
            var runningLen = 0
            for (var i = 0; i < words.length - 1; i++) {
                runningLen += words[i].length + 1
                var diff = Math.abs(runningLen - (totalLen / 2))
                if (diff < minDiff) {
                    minDiff = diff
                    bestMid = i + 1
                }
            }
            var line1 = words.slice(0, bestMid).join(" ")
            var line2 = words.slice(bestMid).join(" ")
            return { text: line1 + "\n" + line2, lineCount: 2 }
        }

        function computeSettled(a) {
            var items = []
            var usableW = root.width * 0.36
            var slotData = []

            for (var slot = 0; slot < 13; slot++) {
                var k = slot - 6
                var absK = Math.min(6, Math.abs(k))
                var basePx = sizeLadder[absK]
                var lyricIdx = a + k
                var rawText = root.useABCDFixture ? "ABCD ABCD ABCD ABCD ABCD ABCD" : (lyricIdx >= 0 && lyricIdx < root.fakeLyrics.length ? root.fakeLyrics[lyricIdx].text : "")
                var formatted = formatLyricText(rawText, basePx, usableW)
                slotData.push({
                    text: formatted.text,
                    lineCount: formatted.lineCount,
                    px: basePx,
                    valid: (lyricIdx >= 0 && lyricIdx < root.fakeLyrics.length) || root.useABCDFixture
                })
            }

            var heights = []
            for (var slot = 0; slot < 13; slot++) {
                heights.push(slotData[slot].lineCount * 1.20 * slotData[slot].px)
            }

            var yCenter = root.height * 0.275 - lyricColumnContainer.y
            var centerYs = new Array(13)
            centerYs[6] = yCenter

            var curY = yCenter
            for (var k = 0; k < 6; k++) {
                var slotK = 6 + k
                var slotNext = 6 + k + 1
                var gap = 0.34 * Math.min(sizeLadder[Math.abs(k)], sizeLadder[Math.abs(k+1)])
                curY += (heights[slotK] / 2) + gap + (heights[slotNext] / 2)
                centerYs[slotNext] = curY
            }

            curY = yCenter
            for (var k = 0; k > -6; k--) {
                var slotK = 6 + k
                var slotPrev = 6 + k - 1
                var gap = 0.34 * Math.min(sizeLadder[Math.abs(k)], sizeLadder[Math.abs(k-1)])
                curY -= (heights[slotK] / 2) + gap + (heights[slotPrev] / 2)
                centerYs[slotPrev] = curY
            }

            for (var slot = 0; slot < 13; slot++) {
                var k = slot - 6
                var absK = Math.min(6, Math.abs(k))
                var opVal = opacityLadder[absK]
                var topY = centerYs[slot] - (heights[slot] / 2)
                items.push({
                    y: topY,
                    pixelSize: slotData[slot].px,
                    opacity: opVal,
                    text: slotData[slot].text,
                    valid: slotData[slot].valid
                })
            }
            return items
        }

        function updateLayout() {
            if (root.lyricMode === "plain") {
                for (var i = 0; i < lineRepeater.count; i++) {
                    var item = lineRepeater.itemAt(i)
                    if (!item) continue
                    var plainIdx = i
                    var txt = (plainIdx < root.fakeLyrics.length) ? root.fakeLyrics[plainIdx].text : ""
                    item.textVal = txt
                    item.validVal = (plainIdx < root.fakeLyrics.length)
                    item.pixelSizeVal = 17
                    item.opacityVal = item.validVal ? 0.85 : 0.0
                    item.y = i * 28
                }
                return
            }
            var a0 = (root.previewProgress >= 0.0) ? Math.max(0, root.activeIndex - 1) : root.oldActiveIndex
            var a1 = root.activeIndex
            var p = (root.previewProgress >= 0.0) ? root.previewProgress : root.scrollProgress

            var L0 = computeSettled(a0)
            var L1 = computeSettled(a1)

            for (var i = 0; i < lineRepeater.count; i++) {
                var item = lineRepeater.itemAt(i)
                if (!item) continue
                var item0 = L0[i]
                var item1 = L1[i]

                item.y = item0.y + (item1.y - item0.y) * p
                item.pixelSizeVal = item0.pixelSize + (item1.pixelSize - item0.pixelSize) * p
                item.opacityVal = item0.opacity + (item1.opacity - item0.opacity) * p
                item.textVal = item1.text
                item.validVal = item1.valid
            }
        }

        Repeater {
            id: lineRepeater
            model: 13
            delegate: Text {
                property real pixelSizeVal: 12
                property real opacityVal: 0.0
                property string textVal: ""
                property bool validVal: false

                anchors.horizontalCenter: parent.horizontalCenter
                y: 0
                width: parent.width
                text: textVal
                color: root.textColor
                font.family: root.fontFamily
                font.pixelSize: pixelSizeVal
                font.weight: root.fontWeightVal
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.WordWrap
                maximumLineCount: 2
                elide: Text.ElideNone
                opacity: validVal ? opacityVal : 0.0
            }
        }

        Component.onCompleted: {
            updateLayout()
        }
    }

    Item {
        anchors.fill: parent
        visible: debugOverlay

        Rectangle {
            x: parent.width * 0.54
            y: parent.height * 0.02
            width: parent.width * 0.36
            height: parent.height * 0.52
            color: "transparent"
            border.color: "#ef4444"
            border.width: 2
            Text {
                text: "Text Column (tilted -6°, center X:0.72, width:0.36, right edge:0.90)"
                color: "#ef4444"
                font.pixelSize: 12
            }
        }
    }
}
