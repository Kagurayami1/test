pragma Singleton
import QtQuick 2.15

QtObject {
    // Colors based on cankao/style.css
    readonly property color bgMain: "#181818"
    readonly property color bgPanel: "#252526"
    readonly property color bgHeader: "#333333"
    readonly property color bgToolbar: "#2d2d30"
    readonly property color bgInput: "#3c3c3c"
    readonly property color bgButton: "#404040"
    readonly property color bgButtonHover: "#505050"
    
    readonly property color borderColor: "#3e3e42"
    readonly property color borderLight: "#555555"
    
    readonly property color textPrimary: "#d4d4d4"
    readonly property color textSecondary: "#999999"
    readonly property color textMuted: "#666666"
    
    readonly property color accentBlue: "#094771"
    readonly property color accentBlueHover: "#0e639c"
    readonly property color accentBlueLight: "#1177bb"
    
    readonly property color statusGreen: "#4CAF50"
    readonly property color statusRed: "#F44336"
    readonly property color statusYellow: "#FFC107"
    
    // Typography
    readonly property string fontFamily: "'Segoe UI', Tahoma, Geneva, Verdana, sans-serif"
    readonly property int fontSizeSmall: 10
    readonly property int fontSizeNormal: 12
    readonly property int fontSizeLarge: 14
    
    // Layout Dimensions
    readonly property int headerHeight: 30
    readonly property int toolbarHeight: 60
    readonly property int statusBarHeight: 25
    readonly property int sidebarWidth: 320
}
