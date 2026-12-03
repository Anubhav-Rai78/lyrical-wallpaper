import QtQuick
import org.kde.taskmanager 0.1 as TaskManager
import org.kde.plasma.plasma5support as P5Support
import org.kde.plasma.plasmoid

WallpaperItem {
    id: root
    property bool maximizedOrFullscreen: false
    property bool onBattery: false
    property bool screenLocked: false

    TaskManager.VirtualDesktopInfo { id: virtualDesktopInfo }
    TaskManager.ActivityInfo { id: activityInfo }

    TaskManager.TasksModel {
        id: tasksModel
        sortMode: TaskManager.TasksModel.SortVirtualDesktop
        groupMode: TaskManager.TasksModel.GroupDisabled
        virtualDesktop: virtualDesktopInfo.currentDesktop
        activity: activityInfo.currentActivity
        screenGeometry: root.parent?.screenGeometry ?? null
        filterByVirtualDesktop: true
        filterByScreen: true
        filterByActivity: true
        filterMinimized: true
        onDataChanged: Qt.callLater(root.refreshWindows)
        onCountChanged: Qt.callLater(root.refreshWindows)
    }

    function refreshWindows() {
        let maxFound = false
        for (let i = 0; i < tasksModel.count; i++) {
            const idx = tasksModel.index(i, 0)
            if (tasksModel.data(idx, TaskManager.AbstractTasksModel.IsWindow)
                && !tasksModel.data(idx, TaskManager.AbstractTasksModel.IsMinimized)
                && (tasksModel.data(idx, TaskManager.AbstractTasksModel.IsMaximized)
                    || tasksModel.data(idx, TaskManager.AbstractTasksModel.IsFullScreen))) {
                maxFound = true
                break
            }
        }
        maximizedOrFullscreen = maxFound
    }

    P5Support.DataSource {
        id: pmSource
        engine: "powermanagement"
        connectedSources: sources
        onSourceAdded: source => { disconnectSource(source); connectSource(source) }
    }

    onOnBatteryChanged: {}
    property bool isDischarging: pmSource.data.Battery ? (pmSource.data.Battery["State"] === "Discharging") : false
}
