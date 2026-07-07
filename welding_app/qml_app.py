import sys
from pathlib import Path

# Ensure the root directory is in sys.path so welding_app can be imported
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtCore import QUrl

from welding_app.config import APP_NAME

def main():
    app = QGuiApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    
    engine = QQmlApplicationEngine()
    
    qml_dir = Path(__file__).parent / "qml"
    
    # Add qml_dir to import path for components
    engine.addImportPath(str(qml_dir))
    
    main_qml = qml_dir / "App.qml"
    
    engine.load(QUrl.fromLocalFile(str(main_qml)))
    
    if not engine.rootObjects():
        sys.exit(-1)
        
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
