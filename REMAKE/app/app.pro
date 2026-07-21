QT += core gui widgets opengl openglwidgets

TEMPLATE = app
CONFIG += console c++17 warn_on
TARGET = REMAKE

DESTDIR = $$OUT_PWD/../bin
OBJECTS_DIR = $$OUT_PWD/obj
MOC_DIR = $$OUT_PWD/moc
RCC_DIR = $$OUT_PWD/rcc

INCLUDEPATH += $$PWD/..

SOURCES += main.cpp

RESOURCES += ../resources/resources.qrc

LIBS += -L$$OUT_PWD/../lib -lnewvisi_core
PRE_TARGETDEPS += $$OUT_PWD/../lib/libnewvisi_core.a

NEWVISI_DEPLOY_VTK_RUNTIME = true
include(../rendering/vtk.pri)
