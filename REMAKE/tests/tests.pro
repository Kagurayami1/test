QT += core gui widgets concurrent testlib opengl openglwidgets

TEMPLATE = app
CONFIG += console c++17 testcase warn_on
TARGET = NewVisiTests

DESTDIR = $$OUT_PWD/../bin
OBJECTS_DIR = $$OUT_PWD/obj
MOC_DIR = $$OUT_PWD/moc

INCLUDEPATH += $$PWD/..

SOURCES += \
    TestMain.cpp \
    TestRightControls.cpp \
    TestBottomMonitor.cpp \
    TestContinuousSurfaceSelector.cpp \
    TestFoundation.cpp \
    TestShell.cpp \
    TestSharedCapabilities.cpp \
    TestSimulationOverlays.cpp \
    TestSimulationViewport.cpp \
    TestTaskExecutionPage.cpp \
    TestWeldTaskSidebar.cpp \
    TestWorkpieceManager.cpp \
    TestWorkpiecePreview.cpp

RESOURCES += ../resources/resources.qrc

LIBS += -L$$OUT_PWD/../lib -lnewvisi_core
PRE_TARGETDEPS += $$OUT_PWD/../lib/libnewvisi_core.a

NEWVISI_DEPLOY_VTK_RUNTIME = true
include(../rendering/vtk.pri)
