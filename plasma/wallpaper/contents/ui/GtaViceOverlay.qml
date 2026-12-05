import QtQuick

Item {
    id: viceRoot

    property bool active: false
    property real centerX: 0
    property real centerWidth: width
    property string foregroundCutoutSource: ""

    visible: active
    anchors.fill: parent

    // Smooth continuous cycle (0.0 = Morning Coral/Pink -> 0.45 = Dusk Magenta/Purple/Blue -> 1.0 = Deep Night)
    property real sunPhase: 0.0

    SequentialAnimation on sunPhase {
        running: viceRoot.active
        loops: Animation.Infinite
        NumberAnimation { from: 0.0; to: 1.0; duration: 75000; easing.type: Easing.InOutSine }
        NumberAnimation { from: 1.0; to: 0.0; duration: 75000; easing.type: Easing.InOutSine }
    }

    // Interpolated Vice City color stops across Morning -> Dusk -> Night
    readonly property color topSkyColor: {
        if (sunPhase < 0.5) {
            var t = sunPhase * 2.0
            return Qt.rgba(
                0.28 + (0.14 - 0.28) * t,
                0.24 + (0.16 - 0.24) * t,
                0.56 + (0.48 - 0.56) * t,
                0.34 + 0.14 * t
            )
        } else {
            var t2 = (sunPhase - 0.5) * 2.0
            return Qt.rgba(
                0.14 + (0.05 - 0.14) * t2,
                0.16 + (0.06 - 0.16) * t2,
                0.48 + (0.22 - 0.48) * t2,
                0.48 + 0.18 * t2
            )
        }
    }

    readonly property color midHorizonColor: {
        if (sunPhase < 0.5) {
            var t = sunPhase * 2.0
            return Qt.rgba(
                0.86 + (0.76 - 0.86) * t,
                0.36 + (0.24 - 0.36) * t,
                0.62 + (0.68 - 0.62) * t,
                0.30 + 0.10 * t
            )
        } else {
            var t2 = (sunPhase - 0.5) * 2.0
            return Qt.rgba(
                0.76 + (0.26 - 0.76) * t2,
                0.24 + (0.11 - 0.24) * t2,
                0.68 + (0.42 - 0.68) * t2,
                0.40 - 0.06 * t2
            )
        }
    }

    readonly property color lowGlowColor: {
        if (sunPhase < 0.5) {
            var t = sunPhase * 2.0
            return Qt.rgba(
                0.98 + (0.58 - 0.98) * t,
                0.54 + (0.28 - 0.54) * t,
                0.44 + (0.64 - 0.44) * t,
                0.28
            )
        } else {
            var t2 = (sunPhase - 0.5) * 2.0
            return Qt.rgba(
                0.58 + (0.12 - 0.58) * t2,
                0.28 + (0.10 - 0.28) * t2,
                0.64 + (0.30 - 0.64) * t2,
                0.28 + 0.16 * t2
            )
        }
    }

    // 1. Center Bedroom Vice City Atmosphere & Diagonal Sun-to-Shadow Sweep
    Item {
        x: viceRoot.centerX
        y: 0
        width: viceRoot.centerWidth
        height: parent.height
        clip: true

        // Pink / Purple / Blue vertical color grade
        Rectangle {
            anchors.fill: parent
            gradient: Gradient {
                GradientStop { position: 0.00; color: viceRoot.topSkyColor }
                GradientStop { position: 0.52; color: viceRoot.midHorizonColor }
                GradientStop { position: 1.00; color: viceRoot.lowGlowColor }
            }
        }

        // Moving diagonal morning-sun-to-twilight-shadow beam across the bedroom wall
        Rectangle {
            width: parent.width * 1.6
            height: parent.height * 1.6
            x: -parent.width * 0.3 + (viceRoot.sunPhase - 0.5) * (parent.width * 0.55)
            y: -parent.height * 0.3 + (viceRoot.sunPhase - 0.5) * (parent.height * 0.25)
            rotation: -24
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0.00; color: Qt.rgba(1.0, 0.62, 0.52, 0.24 * (1.0 - viceRoot.sunPhase)) }
                GradientStop { position: 0.42; color: Qt.rgba(0.82, 0.32, 0.72, 0.14) }
                GradientStop { position: 0.75; color: Qt.rgba(0.14, 0.10, 0.32, 0.22 + 0.28 * viceRoot.sunPhase) }
                GradientStop { position: 1.00; color: Qt.rgba(0.05, 0.06, 0.18, 0.35 + 0.35 * viceRoot.sunPhase) }
            }
        }

        // Subtle nocturnal vignette deepening as sunPhase approaches night
        Rectangle {
            anchors.fill: parent
            color: "#090B1A"
            opacity: 0.06 + (0.34 * viceRoot.sunPhase)
        }
    }
}
