import QtQuick
import QtWebSockets

Item {
    id: root
    width: 640
    height: 200
    property string lastMessage: "waiting..."
    property int rxCount: 0

    Rectangle {
        anchors.fill: parent
        color: "#111827"
        Text {
            objectName: "msgText"
            anchors.centerIn: parent
            text: root.lastMessage
            color: "white"
            font.pixelSize: 20
        }
    }

    WebSocket {
        id: ws
        url: "ws://127.0.0.1:18765"
        active: true
        onTextMessageReceived: message => {
            root.rxCount += 1
            root.lastMessage = message
            console.log("QML_WS_RX:", message)
        }
    }
}
