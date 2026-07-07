import QtQuick 2.15
import QtQuick.Layouts 1.15
import theme 1.0

RowLayout {
    id: root
    spacing: 5
    
    default property alias actions: contentRow.data
    
    RowLayout {
        id: contentRow
        spacing: 5
    }
}
