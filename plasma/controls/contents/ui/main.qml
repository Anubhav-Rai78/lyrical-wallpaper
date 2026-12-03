/*
 * LyricWall stub controls plasmoid (Phase 2).
 * License: GPL-3.0-or-later
 */
import QtQuick
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasmoid

PlasmoidItem {
    id: root
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground

    Text {
        anchors.centerIn: parent
        text: "LyricWall Controls"
        color: "#f8fafc"
        font.pixelSize: 16
    }
}
