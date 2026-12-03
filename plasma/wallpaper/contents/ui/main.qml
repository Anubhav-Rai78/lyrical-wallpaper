/*
 * LyricWall stub wallpaper (Phase 2).
 * License: GPL-3.0-or-later
 */
import QtQuick
import org.kde.plasma.plasmoid

WallpaperItem {
    id: root

    Rectangle {
        anchors.fill: parent
        color: "#0f172a"

        Text {
            anchors.centerIn: parent
            text: "hello"
            color: "#f8fafc"
            font.pixelSize: 48
        }
    }
}
