// "glass": an SDDM login theme matching the hyprlock lock screen.
// Catppuccin Mocha · Qt 6 · see theme.conf for settings.
import QtQuick
import QtQuick.Controls
import QtQuick.Effects

Rectangle {
    id: root
    width: 1920
    height: 1080
    color: crust

    // ---- palette ----
    readonly property color crust:    "#11111b"
    readonly property color base:     "#1e1e2e"
    readonly property color surface:  "#313244"
    readonly property color overlay:  "#6c7086"
    readonly property color subtext:  "#a6adc8"
    readonly property color text:     "#cdd6f4"
    readonly property color blue:     "#89b4fa"
    readonly property color mauve:    "#cba6f7"
    readonly property color green:    "#a6e3a1"
    readonly property color red:      "#f38ba8"
    readonly property color yellow:   "#f9e2af"

    readonly property string fontFamily: config.font || "JetBrainsMono Nerd Font"
    readonly property real s: Math.min(width / 1920, height / 1080) * 1.25 // UI scale

    property int sessionIndex: sessionModel.lastIndex >= 0 ? sessionModel.lastIndex : 0
    property var sessionNames: []
    property bool busy: false
    property date now: new Date()

    Timer { interval: 1000; running: true; repeat: true; onTriggered: root.now = new Date() }

    Connections {
        target: sddm
        function onLoginFailed() {
            root.busy = false
            password.text = ""
            errorText.text = "󰀦  Wrong password, try again"
            shake.restart()
            password.forceActiveFocus()
        }
        function onLoginSucceeded() { outro.start() }
    }

    // First real user, used if SDDM has no "last user" remembered
    property string firstUser: ""
    Repeater {
        model: userModel
        delegate: Item { Component.onCompleted: if (index === 0) root.firstUser = model.name }
    }

    // Collect session names (Hyprland, etc.)
    Repeater {
        model: sessionModel
        delegate: Item {
            Component.onCompleted: {
                var a = root.sessionNames.slice()
                a[index] = model.name
                root.sessionNames = a
            }
        }
    }

    // ================= Background =================
    Image {
        id: wallpaper
        anchors.fill: parent
        source: config.background
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
        visible: false
    }
    MultiEffect {
        anchors.fill: wallpaper
        source: wallpaper
        blurEnabled: true
        blur: 1.0
        blurMax: 64
        brightness: -0.35
        saturation: 0.15
    }

    // Drifting aurora blobs
    Item {
        id: blobs
        anchors.fill: parent
        visible: false

        Rectangle {
            id: blob1
            width: root.width * 0.45; height: width; radius: width / 2
            color: root.blue; opacity: 0.55
            x: root.width * 0.12; y: root.height * 0.15
            SequentialAnimation on x { loops: Animation.Infinite
                NumberAnimation { to: root.width * 0.32; duration: 17000; easing.type: Easing.InOutSine }
                NumberAnimation { to: root.width * 0.12; duration: 17000; easing.type: Easing.InOutSine } }
            SequentialAnimation on y { loops: Animation.Infinite
                NumberAnimation { to: root.height * 0.40; duration: 13000; easing.type: Easing.InOutSine }
                NumberAnimation { to: root.height * 0.15; duration: 13000; easing.type: Easing.InOutSine } }
        }
        Rectangle {
            width: root.width * 0.40; height: width; radius: width / 2
            color: root.mauve; opacity: 0.5
            x: root.width * 0.50; y: root.height * 0.35
            SequentialAnimation on x { loops: Animation.Infinite
                NumberAnimation { to: root.width * 0.30; duration: 15000; easing.type: Easing.InOutSine }
                NumberAnimation { to: root.width * 0.50; duration: 15000; easing.type: Easing.InOutSine } }
            SequentialAnimation on y { loops: Animation.Infinite
                NumberAnimation { to: root.height * 0.05; duration: 19000; easing.type: Easing.InOutSine }
                NumberAnimation { to: root.height * 0.35; duration: 19000; easing.type: Easing.InOutSine } }
        }
    }
    MultiEffect {
        anchors.fill: blobs
        source: blobs
        blurEnabled: true
        blur: 1.0
        blurMax: 64
        blurMultiplier: 4
        opacity: 0.35
    }

    // Subtle vignette
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0.0; color: Qt.rgba(0.07, 0.07, 0.11, 0.55) }
            GradientStop { position: 0.5; color: "transparent" }
            GradientStop { position: 1.0; color: Qt.rgba(0.07, 0.07, 0.11, 0.65) }
        }
    }

    // ================= Corners =================
    Text {
        anchors { left: parent.left; top: parent.top; margins: 30 * root.s }
        text: "\uf108  " + sddm.hostName
        visible: sddm.hostName !== ""
        color: root.subtext
        font { family: root.fontFamily; pixelSize: 15 * root.s }
    }

    Row {
        anchors { right: parent.right; top: parent.top; margins: 30 * root.s }
        spacing: 8 * root.s
        visible: keyboard.capsLock
        Text { text: "󰪛  Caps Lock is on"; color: root.yellow; font { family: root.fontFamily; pixelSize: 15 * root.s } }
    }

    // Session picker (click to cycle)
    CornerButton {
        anchors { left: parent.left; bottom: parent.bottom; margins: 26 * root.s }
        label: "󰧨  " + (root.sessionNames[root.sessionIndex] || "Session") + "  󰅀"
        tip: "Change session"
        onClicked: root.sessionIndex = (root.sessionIndex + 1) % Math.max(1, sessionModel.rowCount())
    }

    Row {
        anchors { right: parent.right; bottom: parent.bottom; margins: 26 * root.s }
        spacing: 10 * root.s
        CornerButton { label: "󰒲"; tip: "Sleep";     visible: sddm.canSuspend;  onClicked: sddm.suspend() }
        CornerButton { label: "󰜉"; tip: "Restart";   visible: sddm.canReboot;   onClicked: sddm.reboot() }
        CornerButton { label: "󰐥"; tip: "Shut down"; visible: sddm.canPowerOff; onClicked: sddm.powerOff(); hoverColor: root.red }
    }

    // ================= Centre card =================
    Item {
        id: cardWrap
        anchors.centerIn: parent
        width: card.width; height: card.height
        opacity: 0
        scale: 0.92
        transform: Translate { id: shakeT }

        ParallelAnimation {
            id: intro
            running: true
            NumberAnimation { target: cardWrap; property: "opacity"; to: 1; duration: 900; easing.type: Easing.OutCubic }
            NumberAnimation { target: cardWrap; property: "scale"; to: 1; duration: 900; easing.type: Easing.OutBack }
        }
        SequentialAnimation {
            id: shake
            ColorAnimation { target: card; property: "border.color"; to: root.red; duration: 80 }
            NumberAnimation { target: shakeT; property: "x"; to: -18; duration: 50 }
            NumberAnimation { target: shakeT; property: "x"; to: 16; duration: 60 }
            NumberAnimation { target: shakeT; property: "x"; to: -12; duration: 60 }
            NumberAnimation { target: shakeT; property: "x"; to: 8; duration: 60 }
            NumberAnimation { target: shakeT; property: "x"; to: 0; duration: 60 }
            ColorAnimation { target: card; property: "border.color"; to: Qt.rgba(0.54, 0.71, 0.98, 0.45); duration: 900 }
        }
        ParallelAnimation {
            id: outro
            NumberAnimation { target: cardWrap; property: "opacity"; to: 0; duration: 400 }
            NumberAnimation { target: cardWrap; property: "scale"; to: 1.08; duration: 400; easing.type: Easing.InCubic }
        }

        // drop shadow
        MultiEffect {
            anchors.fill: card
            source: card
            shadowEnabled: true
            shadowColor: "#000000"
            shadowOpacity: 0.6
            shadowBlur: 1.0
            shadowVerticalOffset: 12
        }

        Rectangle {
            id: card
            width: 460 * root.s
            height: col.implicitHeight + 64 * root.s
            radius: 28 * root.s
            color: Qt.rgba(0.12, 0.12, 0.18, 0.62)
            border.width: 2
            border.color: Qt.rgba(0.54, 0.71, 0.98, 0.45)

            Column {
                id: col
                anchors.centerIn: parent
                width: parent.width - 64 * root.s
                spacing: 12 * root.s

                // Avatar with pulsing ring
                Item {
                    width: 92 * root.s; height: width
                    anchors.horizontalCenter: parent.horizontalCenter
                    Rectangle {
                        id: ring
                        anchors.centerIn: parent
                        width: parent.width; height: width; radius: width / 2
                        color: "transparent"; border.width: 2; border.color: root.mauve
                        SequentialAnimation on scale { loops: Animation.Infinite
                            NumberAnimation { from: 1; to: 1.35; duration: 2200; easing.type: Easing.OutCubic }
                            PauseAnimation { duration: 600 } }
                        SequentialAnimation on opacity { loops: Animation.Infinite
                            NumberAnimation { from: 0.8; to: 0; duration: 2200; easing.type: Easing.OutCubic }
                            PauseAnimation { duration: 600 } }
                    }
                    Rectangle {
                        anchors.fill: parent
                        radius: width / 2
                        gradient: Gradient {
                            orientation: Gradient.Horizontal
                            GradientStop { position: 0; color: root.blue }
                            GradientStop { position: 1; color: root.mauve }
                        }
                        Text {
                            anchors.centerIn: parent
                            text: (username.text || "?").charAt(0).toUpperCase()
                            color: root.crust
                            font { family: root.fontFamily; pixelSize: 40 * root.s; bold: true }
                        }
                    }
                }

                Text {
                    anchors.horizontalCenter: parent.horizontalCenter
                    text: {
                        var h = root.now.getHours()
                        var g = h < 5 ? "Up late" : h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening"
                        var u = username.text
                        return g + (u ? ", " + u.charAt(0).toUpperCase() + u.slice(1) : "")
                    }
                    color: root.subtext
                    font { family: root.fontFamily; pixelSize: 18 * root.s }
                }

                Text {
                    anchors.horizontalCenter: parent.horizontalCenter
                    textFormat: Text.StyledText
                    text: "<font color='" + root.blue + "'>" + Qt.formatTime(root.now, "HH") + "</font>"
                        + "<font color='" + root.overlay + "'>:</font>"
                        + "<font color='" + root.mauve + "'>" + Qt.formatTime(root.now, "mm") + "</font>"
                    font { family: root.fontFamily; pixelSize: 84 * root.s; weight: Font.ExtraBold }
                }

                Text {
                    anchors.horizontalCenter: parent.horizontalCenter
                    text: Qt.formatDate(root.now, "dddd, d MMMM")
                    color: root.text
                    font { family: root.fontFamily; pixelSize: 17 * root.s }
                }

                Item { width: 1; height: 6 * root.s }

                GlassField {
                    id: username
                    icon: "\uf007"
                    text: userModel.lastUser || root.firstUser
                    placeholderText: "Username"
                    KeyNavigation.tab: password
                    onAccepted: password.forceActiveFocus()
                }

                GlassField {
                    id: password
                    icon: "󰌾"
                    echoMode: TextInput.Password
                    passwordCharacter: "●"
                    placeholderText: "Password"
                    focus: true
                    KeyNavigation.tab: username
                    onAccepted: root.doLogin()
                    onTextChanged: errorText.text = ""

                    // Arrow / login button
                    Rectangle {
                        id: go
                        anchors { right: parent.right; verticalCenter: parent.verticalCenter; rightMargin: 6 * root.s }
                        width: parent.height - 12 * root.s; height: width; radius: 10 * root.s
                        gradient: Gradient {
                            orientation: Gradient.Horizontal
                            GradientStop { position: 0; color: root.blue }
                            GradientStop { position: 1; color: root.mauve }
                        }
                        scale: goMouse.pressed ? 0.9 : goMouse.containsMouse ? 1.08 : 1
                        Behavior on scale { NumberAnimation { duration: 150; easing.type: Easing.OutBack } }
                        Text {
                            anchors.centerIn: parent
                            text: root.busy ? "󰔟" : "󰁔"
                            color: root.crust
                            font { family: root.fontFamily; pixelSize: 20 * root.s }
                            RotationAnimation on rotation { running: root.busy; from: 0; to: 360; duration: 900; loops: Animation.Infinite }
                        }
                        MouseArea { id: goMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.doLogin() }
                    }
                }

                Text {
                    id: errorText
                    anchors.horizontalCenter: parent.horizontalCenter
                    height: 20 * root.s
                    text: ""
                    color: root.red
                    font { family: root.fontFamily; pixelSize: 14 * root.s }
                }
            }
        }
    }

    function doLogin() {
        if (root.busy || !username.text) return
        root.busy = true
        errorText.text = ""
        sddm.login(username.text, password.text, root.sessionIndex)
    }

    Component.onCompleted: password.forceActiveFocus()

    // ================= Components =================
    component GlassField: TextField {
        id: field
        property string icon: ""
        width: parent ? parent.width : 300
        height: 52 * root.s
        leftPadding: 46 * root.s
        rightPadding: 56 * root.s
        color: root.text
        placeholderTextColor: root.overlay
        selectionColor: root.mauve
        selectedTextColor: root.crust
        font { family: root.fontFamily; pixelSize: 16 * root.s }
        verticalAlignment: TextInput.AlignVCenter
        background: Rectangle {
            radius: 16 * root.s
            color: Qt.rgba(0.09, 0.09, 0.15, 0.85)
            border.width: field.activeFocus ? 2 : 1
            border.color: field.activeFocus ? root.blue : Qt.rgba(1, 1, 1, 0.12)
            Behavior on border.color { ColorAnimation { duration: 200 } }
            Text {
                anchors { left: parent.left; leftMargin: 17 * root.s; verticalCenter: parent.verticalCenter }
                text: field.icon
                color: field.activeFocus ? root.blue : root.subtext
                font { family: root.fontFamily; pixelSize: 17 * root.s }
            }
        }
    }

    component CornerButton: Rectangle {
        id: btn
        property string label: ""
        property string tip: ""
        property color hoverColor: root.blue
        signal clicked()
        width: lbl.implicitWidth + 28 * root.s
        height: 40 * root.s
        radius: 12 * root.s
        color: area.containsMouse ? Qt.rgba(1, 1, 1, 0.10) : Qt.rgba(0.12, 0.12, 0.18, 0.55)
        border.width: 1
        border.color: area.containsMouse ? btn.hoverColor : Qt.rgba(1, 1, 1, 0.10)
        Behavior on color { ColorAnimation { duration: 150 } }
        Text {
            id: lbl
            anchors.centerIn: parent
            text: btn.label
            color: area.containsMouse ? btn.hoverColor : root.subtext
            font { family: root.fontFamily; pixelSize: 15 * root.s }
        }
        MouseArea {
            id: area
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: btn.clicked()
            ToolTip.visible: containsMouse && btn.tip !== ""
            ToolTip.text: btn.tip
            ToolTip.delay: 500
        }
    }
}
