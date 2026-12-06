import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Dialogs as Dialogs
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

Kirigami.ScrollablePage {
    id: configPage

    property string cfg_Image: ""
    property string cfg_PrivacyGateImage: ""
    property string cfg_TextColor: "#141414"
    property bool cfg_ShowVinylStrip: true

    Dialogs.FileDialog {
        id: wallpaperPicker
        title: i18n("Choose Wallpaper Image")
        nameFilters: [i18n("Images (*.png *.jpg *.jpeg *.webp)"), i18n("All files (*)")]
        onAccepted: {
            var raw = String(selectedFile)
            cfg_Image = raw.startsWith("file://") ? raw.slice(7) : raw
        }
    }

    Dialogs.FileDialog {
        id: privacyPicker
        title: i18n("Choose Privacy Gate Image")
        nameFilters: [i18n("Images (*.png *.jpg *.jpeg *.webp)"), i18n("All files (*)")]
        onAccepted: {
            var raw = String(selectedFile)
            cfg_PrivacyGateImage = raw.startsWith("file://") ? raw.slice(7) : raw
        }
    }

    Kirigami.FormLayout {
        QQC2.TextField {
            Kirigami.FormData.label: i18n("Wallpaper image:")
            Layout.fillWidth: true
            text: configPage.cfg_Image
            placeholderText: i18n("Default LyricalWallpaper image")
            onTextEdited: configPage.cfg_Image = text
        }

        QQC2.Button {
            Kirigami.FormData.label: ""
            text: i18n("Browse Wallpaper...")
            onClicked: wallpaperPicker.open()
        }

        QQC2.TextField {
            Kirigami.FormData.label: i18n("Privacy gate image:")
            Layout.fillWidth: true
            text: configPage.cfg_PrivacyGateImage
            placeholderText: i18n("Default privacy gate image")
            onTextEdited: configPage.cfg_PrivacyGateImage = text
        }

        QQC2.Button {
            Kirigami.FormData.label: ""
            text: i18n("Browse Privacy Gate...")
            onClicked: privacyPicker.open()
        }

        QQC2.TextField {
            Kirigami.FormData.label: i18n("Lyric text color:")
            text: configPage.cfg_TextColor
            placeholderText: "#141414"
            onTextEdited: configPage.cfg_TextColor = text
        }

        QQC2.CheckBox {
            Kirigami.FormData.label: i18n("Vinyl & track strip:")
            text: i18n("Show left kinetic track & vinyl strip")
            checked: configPage.cfg_ShowVinylStrip
            onToggled: configPage.cfg_ShowVinylStrip = checked
        }
    }
}
