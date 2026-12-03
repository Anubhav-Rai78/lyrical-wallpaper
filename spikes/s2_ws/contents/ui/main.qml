import QtQuick
import QtWebSockets
import org.kde.plasma.plasmoid

WallpaperItem {
    id: root
    property string lastMessage: "waiting..."

    Rectangle {
        anchors.fill: parent
        color: "#111827"
        Text {
            anchors.centerIn: parent
            text: root.lastMessage
            color: "white"
            font.pixelSize: 28
        }
    }

    WebSocket {
        id: ws
        url: "ws://127.0.0.1:18765"
        active: true
        onTextMessageReceived: message => {
            root.lastMessage = message
        }
        onStatusChanged: status => {
            if (status === WebSocket.Error) {
                root.lastMessage = "WS error: " + ws.errorString
            }
        }
    }
}
