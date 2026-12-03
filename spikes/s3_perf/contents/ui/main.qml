import QtQuick
import org.kde.plasma.plasmoid

WallpaperItem {
    id: root
    readonly property string mode: root.configuration.Mode || "anim60"

    Rectangle {
        anchors.fill: parent
        color: "#0f172a"

        Text {
            id: animItem
            anchors.horizontalCenter: parent.horizontalCenter
            y: parent.height * 0.45
            text: "LyricWall S3 (" + root.mode + ")"
            color: "white"
            font.pixelSize: 42
            visible: root.mode !== "static"

            SequentialAnimation on y {
                running: root.mode === "anim60"
                loops: Animation.Infinite
                NumberAnimation { from: root.height * 0.35; to: root.height * 0.55; duration: 1000; easing.type: Easing.InOutSine }
                NumberAnimation { from: root.height * 0.55; to: root.height * 0.35; duration: 1000; easing.type: Easing.InOutSine }
            }
        }
    }
}
