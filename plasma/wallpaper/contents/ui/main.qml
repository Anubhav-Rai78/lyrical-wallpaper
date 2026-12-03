/*
 * LyricWall live synced-lyrics wallpaper (Phase 5 - Layout Feedback)
 * License: GPL-3.0-or-later
 */
import QtQuick
import org.kde.plasma.plasmoid

WallpaperItem {
    id: root

    readonly property var fakeLyrics: [
        { t: 0.0, text: "System boot sequence initialized..." },
        { t: 3.0, text: "LyricWall background daemon active." },
        { t: 6.0, text: "Loading quantum resonance filters..." },
        { t: 9.0, text: "Tracing velocity across digital horizons." },
        { t: 12.0, text: "Neon pulse echoing through the glass." },
        { t: 15.0, text: "When the silence speaks louder than code," },
        { t: 18.0, text: "We find the rhythm in the static." },
        { t: 21.0, text: "Harder, better, faster, stronger flows." },
        { t: 24.0, text: "Shifting colors in the spectrum of time." },
        { t: 27.0, text: "Aethelgard whispers through the pine." },
        { t: 30.0, text: "Tracing constellations on the screen." },
        { t: 33.0, text: "Breathe in the synthetic atmosphere." },
        { t: 36.0, text: "Every pixel aligned with intention." },
        { t: 39.0, text: "Memory addresses flowing like rivers." },
        { t: 42.0, text: "Subtle vibrations in the hardware core." },
        { t: 45.0, text: "Dancing shadows of the white border." },
        { t: 48.0, text: "Unbounded freedom in the open workspace." },
        { t: 51.0, text: "Translating ancient scripts to modern light." },
        { t: 54.0, text: "Harmonizing frequency with emotion." },
        { t: 57.0, text: "The horizon extends beyond the frame." },
        { t: 60.0, text: "Infinite recursion of gentle motion." },
        { t: 63.0, text: "Quiet moments before the next build." },
        { t: 66.0, text: "Empowered by local intelligence." },
        { t: 69.0, text: "Anchored firmly in the present moment." },
        { t: 72.0, text: "Resonant waves across the virtual plain." },
        { t: 75.0, text: "Patience is the currency of creation." },
        { t: 78.0, text: "Guiding light through complex logic." },
        { t: 81.0, text: "Seamless transition from thought to text." },
        { t: 84.0, text: "All systems operating at peak harmony." },
        { t: 87.0, text: "LyricWall Phase 5 preview complete." }
    ]

    property real playbackTime: 0.0
    property string wallpaperState: "LIVE"
    property bool privacyMode: false
    property string fontFamily: "Inter"
    property string textColor: "#1a1a1a"
    property bool debugOverlay: false

    Timer {
        id: lyricTimer
        interval: 100
        running: wallpaperState === "LIVE" && !privacyMode
        repeat: true
        onTriggered: {
            playbackTime += 0.1
            if (playbackTime > 90.0) {
                playbackTime = 0.0
            }
        }
    }

    function getActiveIndex() {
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

    property int currentIndex: getActiveIndex()

    Rectangle {
        id: bgContainer
        anchors.fill: parent
        color: privacyMode || wallpaperState === "PRIVACY" ? "#090d16" : "#ffffff"

        Image {
            id: wallpaperImage
            anchors.fill: parent
            source: (privacyMode || wallpaperState === "PRIVACY") ? "" : "file:///home/anubhav/Pictures/Camera/white border.png"
            fillMode: Image.PreserveAspectCrop
            visible: !privacyMode && wallpaperState !== "PRIVACY"
        }

        Rectangle {
            anchors.fill: parent
            color: "#000000"
            opacity: privacyMode || wallpaperState === "PRIVACY" ? 0.95 : 0.0
            Behavior on opacity { NumberAnimation { duration: 500 } }
        }
    }

    Item {
        id: leftStrip
        anchors.left: parent.left
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        width: parent.width * 0.085
        visible: wallpaperState === "LIVE" && !privacyMode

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
                    Behavior on height { SpringAnimation { spring: 3.0; damping: 0.4 } }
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
        visible: wallpaperState === "LIVE" && !privacyMode

        Column {
            anchors.centerIn: parent
            spacing: 8
            Repeater {
                model: 5
                Text {
                    text: "0" + (currentIndex + index + 1)
                    color: index === 0 ? "#0f172a" : "#64748b"
                    font.family: fontFamily
                    font.pixelSize: index === 0 ? 13 : 10
                    font.bold: index === 0
                }
            }
        }
    }

    Item {
        id: lyricColumnContainer
        x: parent.width * 0.43
        y: parent.height * 0.02
        width: parent.width * 0.50
        height: parent.height * 0.54
        visible: wallpaperState === "LIVE" && !privacyMode

        transform: Rotation {
            origin.x: lyricColumnContainer.width / 2
            origin.y: lyricColumnContainer.height / 2
            angle: -6
        }

        property real scrollOffset: currentIndex

        Behavior on scrollOffset {
            SpringAnimation {
                spring: 4.0
                damping: 0.65
            }
        }

        Item {
            anchors.fill: parent

            Repeater {
                model: 11
                delegate: Item {
                    id: slotItem
                    required property int index

                    readonly property real distanceFromMiddle: (index - 5) + (lyricColumnContainer.scrollOffset - Math.floor(lyricColumnContainer.scrollOffset))
                    readonly property int targetIndex: Math.floor(lyricColumnContainer.scrollOffset) + (index - 5)
                    readonly property bool isValid: targetIndex >= 0 && targetIndex < root.fakeLyrics.length

                    width: parent.width
                    height: 36
                    y: (parent.height / 2) + ((index - 5) * 38) - 18

                    readonly property real curveFactor: Math.max(0.0, Math.cos(distanceFromMiddle * 0.28 * Math.PI))
                    
                    scale: isValid ? (0.25 + (0.85 * curveFactor)) : 0.2
                    opacity: isValid ? (0.15 + (0.85 * curveFactor)) : 0.0

                    Behavior on scale {
                        SpringAnimation { spring: 4.0; damping: 0.7 }
                    }
                    Behavior on opacity {
                        NumberAnimation { duration: 150 }
                    }

                    Text {
                        anchors.centerIn: parent
                        text: isValid ? root.fakeLyrics[targetIndex].text : ""
                        color: root.textColor
                        font.family: root.fontFamily
                        font.pixelSize: 24
                        font.bold: Math.abs(distanceFromMiddle) < 0.5
                        horizontalAlignment: Text.AlignHCenter
                        wrapMode: Text.WordWrap
                        maximumLineCount: 2
                        elide: Text.ElideRight
                        width: parent.width * 0.9
                    }
                }
            }
        }
    }

    Item {
        anchors.fill: parent
        visible: debugOverlay

        Rectangle {
            x: parent.width * 0.43
            y: parent.height * 0.02
            width: parent.width * 0.50
            height: parent.height * 0.54
            color: "transparent"
            border.color: "#ef4444"
            border.width: 2
            Text {
                text: "Text Column (tilted -6°)"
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
            Text {
                text: "Posters Obstacle"
                color: "#b45309"
                font.pixelSize: 12
            }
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
            Text {
                text: "Head Obstacle"
                color: "#047857"
                font.pixelSize: 12
            }
        }
    }

    Text {
        anchors.bottom: parent.bottom
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottomMargin: 32
        text: wallpaperState === "STATIC" ? "LyricWall [STATIC MODE]" : (privacyMode || wallpaperState === "PRIVACY" ? "LyricWall [PRIVACY MODE]" : "")
        color: "#64748b"
        font.family: fontFamily
        font.pixelSize: 13
        visible: wallpaperState !== "LIVE" || privacyMode
    }
}