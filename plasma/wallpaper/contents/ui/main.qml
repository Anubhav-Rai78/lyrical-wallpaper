/*
 * LyricWall live synced-lyrics wallpaper (Phase 5)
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
        color: privacyMode || wallpaperState === "PRIVACY" ? "#090d16" : "#1e293b"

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
            opacity: privacyMode || wallpaperState === "PRIVACY" ? 0.95 : 0.35
            Behavior on opacity { NumberAnimation { duration: 500 } }
        }
    }

    Item {
        id: leftStrip
        anchors.left: parent.left
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        width: parent.width * 0.12
        visible: wallpaperState === "LIVE" && !privacyMode

        Column {
            anchors.centerIn: parent
            spacing: 12
            Repeater {
                model: 8
                Rectangle {
                    width: 4
                    height: (Math.sin(playbackTime * 3 + index * 0.8) + 1.2) * 16
                    color: "#38bdf8"
                    opacity: 0.7
                    radius: 2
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
        width: parent.width * 0.12
        visible: wallpaperState === "LIVE" && !privacyMode

        Column {
            anchors.centerIn: parent
            spacing: 8
            Repeater {
                model: 5
                Text {
                    text: "0" + (currentIndex + index + 1)
                    color: index === 0 ? "#f8fafc" : "#64748b"
                    font.family: fontFamily
                    font.pixelSize: index === 0 ? 14 : 11
                    font.bold: index === 0
                }
            }
        }
    }

    Item {
        id: lyricWall
        anchors.centerIn: parent
        width: parent.width * 0.60
        height: parent.height * 0.70
        visible: wallpaperState === "LIVE" && !privacyMode

        Item {
            anchors.fill: parent

            Repeater {
                model: 7
                delegate: Item {
                    id: slotItem
                    required property int index

                    property int offset: index - 3
                    property int targetIndex: root.currentIndex + offset
                    property bool isValid: targetIndex >= 0 && targetIndex < root.fakeLyrics.length

                    width: parent.width
                    height: 48
                    y: (parent.height / 2) + (offset * 60) - 24

                    Behavior on y {
                        SpringAnimation {
                            spring: 3.5
                            damping: 0.6
                        }
                    }

                    opacity: {
                        if (!isValid) return 0.0
                        if (offset === 0) return 1.0
                        if (Math.abs(offset) === 1) return 0.7
                        if (Math.abs(offset) === 2) return 0.4
                        return 0.15
                    }
                    Behavior on opacity {
                        NumberAnimation { duration: 300 }
                    }

                    scale: {
                        if (!isValid) return 0.8
                        if (offset === 0) return 1.15
                        if (Math.abs(offset) === 1) return 0.95
                        return 0.85
                    }
                    Behavior on scale {
                        SpringAnimation {
                            spring: 3.5
                            damping: 0.5
                        }
                    }

                    Text {
                        anchors.centerIn: parent
                        text: isValid ? root.fakeLyrics[targetIndex].text : ""
                        color: offset === 0 ? "#f8fafc" : "#94a3b8"
                        font.family: root.fontFamily
                        font.pixelSize: offset === 0 ? 28 : 20
                        font.bold: offset === 0
                        horizontalAlignment: Text.AlignHCenter
                        elide: Text.ElideRight
                        width: parent.width
                    }
                }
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
