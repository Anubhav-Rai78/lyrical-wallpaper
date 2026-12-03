/*
 * LyricWall live synced-lyrics wallpaper (Layout Fix 5 - Single Line Enforcement & Strict Bounds)
 * License: GPL-3.0-or-later
 */
import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid

WallpaperItem {
    id: root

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
        { t: 87.0, text: "Layout Fix 5 complete." }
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

    readonly property var baseLadder: [44, 34, 27, 22, 18, 15, 12]
    readonly property var opacityLadder: [1.00, 0.78, 0.60, 0.45, 0.33, 0.22, 0.00]
    readonly property int fontWeightVal: 500

    Timer {
        id: lyricTimer
        interval: 100
        repeat: true
        running: scrollProgress >= 1.0 && testModeVariant === ""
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
        if (activeIndex !== oldActiveIndex) {
            var delta = Math.abs(activeIndex - oldActiveIndex)
            anim.duration = (delta > 1) ? 250 : 380
            scrollProgress = 0.0
            anim.restart()
        }
    }

    onScrollProgressChanged: {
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
        running: testModeVariant !== "transition"
        onRunningChanged: {
            if (!running) {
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
        x: parent.width * 0.545
        y: parent.height * 0.02
        width: parent.width * 0.35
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

        function computeSettled(a) {
            var items = []
            var usableW = root.width * 0.35
            var pxSlots = []

            for (var slot = 0; slot < 13; slot++) {
                var k = slot - 6
                var absK = Math.min(6, Math.abs(k))
                var basePx = baseLadder[absK]
                var lyricIdx = a + k
                var rawText = root.useABCDFixture ? "ABCD ABCD ABCD ABCD ABCD ABCD" : (lyricIdx >= 0 && lyricIdx < root.fakeLyrics.length ? root.fakeLyrics[lyricIdx].text : "")
                measurer.font.pixelSize = basePx
                measurer.text = rawText
                var wNat = measurer.width
                var pxVal = (wNat <= usableW) ? basePx : Math.max(12, Math.floor(basePx * (usableW / wNat)))
                pxSlots.push({
                    text: rawText,
                    px: pxVal,
                    valid: (lyricIdx >= 0 && lyricIdx < root.fakeLyrics.length) || root.useABCDFixture
                })
            }

            // Outward taper enforcement
            for (var k = -1; k >= -6; k--) {
                var slot = k + 6
                var nextSlot = slot + 1
                pxSlots[slot].px = Math.min(pxSlots[slot].px, Math.max(12, Math.floor(pxSlots[nextSlot].px * 0.92)))
            }
            for (var k = 1; k <= 6; k++) {
                var slot = k + 6
                var prevSlot = slot - 1
                pxSlots[slot].px = Math.min(pxSlots[slot].px, Math.max(12, Math.floor(pxSlots[prevSlot].px * 0.92)))
            }

            var heights = []
            for (var slot = 0; slot < 13; slot++) {
                heights.push(1.22 * pxSlots[slot].px)
            }

            var yCenter = root.height * 0.275 - lyricColumnContainer.y
            var centerYs = new Array(13)
            centerYs[6] = yCenter

            var curY = yCenter
            for (var k = 0; k < 6; k++) {
                var slotK = 6 + k
                var slotNext = 6 + k + 1
                var px1 = pxSlots[slotK].px
                var px2 = pxSlots[slotNext].px
                var gap = 0.34 * Math.min(px1, px2)
                curY += (heights[slotK] / 2) + gap + (heights[slotNext] / 2)
                centerYs[slotNext] = curY
            }

            curY = yCenter
            for (var k = 0; k > -6; k--) {
                var slotK = 6 + k
                var slotPrev = 6 + k - 1
                var px1 = pxSlots[slotK].px
                var px2 = pxSlots[slotPrev].px
                var gap = 0.34 * Math.min(px1, px2)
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
                    pixelSize: pxSlots[slot].px,
                    opacity: opVal,
                    text: pxSlots[slot].text,
                    valid: pxSlots[slot].valid
                })
            }
            return items
        }

        function updateLayout() {
            var a0 = root.oldActiveIndex
            var a1 = root.activeIndex
            var p = root.scrollProgress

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
                wrapMode: Text.NoWrap
                maximumLineCount: 1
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
            x: parent.width * 0.545
            y: parent.height * 0.02
            width: parent.width * 0.35
            height: parent.height * 0.52
            color: "transparent"
            border.color: "#ef4444"
            border.width: 2
            Text {
                text: "Text Column (tilted -6°, center X:0.72, width:0.35, right edge:0.895)"
                color: "#ef4444"
                font.pixelSize: 12
            }
        }

        Rectangle {
            x: parent.width * 0.29
            y: parent.height * 0.0
            width: parent.width * 0.25
            height: parent.height * 0.22
            color: "#f59e0b"
            opacity: 0.3
            border.color: "#d97706"
            border.width: 2
        }

        Rectangle {
            x: parent.width * 0.46
            y: parent.height * 0.52
            width: parent.width * 0.11
            height: parent.height * 0.18
            color: "#10b981"
            opacity: 0.3
            border.color: "#059669"
            border.width: 2
        }
    }
}
