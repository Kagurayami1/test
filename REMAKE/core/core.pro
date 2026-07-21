QT += core gui widgets concurrent opengl openglwidgets

include(../rendering/vtk.pri)

TEMPLATE = lib
CONFIG += staticlib c++17 warn_on
TARGET = newvisi_core

DESTDIR = $$OUT_PWD/../lib
OBJECTS_DIR = $$OUT_PWD/obj
MOC_DIR = $$OUT_PWD/moc
UI_DIR = $$OUT_PWD/ui
RCC_DIR = $$OUT_PWD/rcc

INCLUDEPATH += $$PWD/..

HEADERS += \
    ../app/AppContext.h \
    ../dialogs/AIAssistDialog.h \
    ../dialogs/WorkpieceDeleteDialog.h \
    ../dialogs/WorkpieceRenameDialog.h \
    ../models/AppStatusModel.h \
    ../models/CancellationToken.h \
    ../models/DataSource.h \
    ../models/ExecutionTypes.h \
    ../models/GeometryData.h \
    ../models/HardwareTypes.h \
    ../models/OperationResult.h \
    ../models/PageId.h \
    ../models/ReportTypes.h \
    ../models/WeldTaskData.h \
    ../models/WorkpieceData.h \
    ../hardware/HardwareBackendFactory.h \
    ../hardware/HardwareCallGuard.h \
    ../hardware/HardwareParameterValidator.h \
    ../hardware/HardwareSession.h \
    ../hardware/ICameraBackend.h \
    ../hardware/IRobotBackend.h \
    ../hardware/StubBackends.h \
    ../pages/device_management/DeviceManagementPage.h \
    ../pages/ai_assist/AIAssistPage.h \
    ../pages/global_params/GlobalParamsPage.h \
    ../pages/production_report/ProductionReportPage.h \
    ../pages/task_execution/TaskExecutionPage.h \
    ../pages/task_execution/TaskExecutionController.h \
    ../pages/task_execution/controls/AxisMonitorModel.h \
    ../pages/task_execution/controls/RightControlSidebar.h \
    ../pages/task_execution/monitor/AlarmModel.h \
    ../pages/task_execution/monitor/BottomMonitorPanel.h \
    ../pages/task_execution/monitor/IoStateModel.h \
    ../pages/task_execution/monitor/LogModel.h \
    ../pages/task_execution/SimulationController.h \
    ../pages/task_execution/SimulationModelListModel.h \
    ../pages/task_execution/overlays/SimulationOverlayModel.h \
    ../pages/task_execution/overlays/SimulationOverlays.h \
    ../pages/task_execution/WeldTaskController.h \
    ../pages/task_execution/WeldTaskModel.h \
    ../pages/task_execution/WeldTaskSidebar.h \
    ../pages/workpiece_manager/WorkpieceCardView.h \
    ../pages/workpiece_manager/WorkpieceCatalogModel.h \
    ../pages/workpiece_manager/WorkpieceCategoryModel.h \
    ../pages/workpiece_manager/WorkpieceCommandController.h \
    ../pages/workpiece_manager/WorkpieceFilterModel.h \
    ../pages/workpiece_manager/WorkpieceManagerController.h \
    ../pages/workpiece_manager/WorkpieceManagerPage.h \
    ../pages/workpiece_preview/WorkpiecePreviewController.h \
    ../pages/workpiece_preview/FrameRateSampler.h \
    ../pages/workpiece_preview/WorkpiecePreviewPage.h \
    ../pages/workpiece_preview/WorkpiecePreviewSidebarPresenter.h \
    ../pages/workpiece_preview/WorkpieceViewportOverlay.h \
    ../pages/workpiece_preview/WorkpieceViewportPresenter.h \
    ../pages/workpiece_preview/rendering/ContinuousSurfaceSelector.h \
    ../pages/workpiece_preview/rendering/WorkpieceGeometryScene.h \
    ../pages/workpiece_preview/rendering/WorkpieceInteractionController.h \
    ../services/AppLogService.h \
    ../services/CaptureOverlayService.h \
    ../services/ExecutionStateMachine.h \
    ../services/GeometryService.h \
    ../services/ResourceLocator.h \
    ../services/RuntimeEventStore.h \
    ../services/StorageServices.h \
    ../services/TaskExecutor.h \
    ../services/TelemetryService.h \
    ../services/ThumbnailService.h \
    ../services/TransformService.h \
    ../services/WeldTaskService.h \
    ../services/WorkpieceDataService.h \
    ../services/WorkpieceOperationsService.h \
    ../widgets/workpiece/WorkpieceDetailsSidebar.h \
    ../rendering/MujocoRuntime.h \
    ../pages/workpiece_preview/rendering/GeometryViewport.h \
    ../rendering/vtk/VtkRenderScheduler.h \
    ../rendering/vtk/VtkViewState.h \
    ../rendering/vtk/VtkViewportBase.h \
    ../rendering/vtk/layers/VtkPointCloudLayer.h \
    ../rendering/OpenGlSurfaceFormat.h \
    ../rendering/MuJoCoScene.h \
    ../rendering/SimulationModelService.h \
    ../rendering/SimulationSession.h \
    ../rendering/SimulationViewport.h \
    ../shell/IPageLifecycle.h \
    ../shell/AIAssistButton.h \
    ../shell/GlobalParamsMenu.h \
    ../shell/MainToolBar.h \
    ../shell/MainWindow.h \
    ../shell/NavigationController.h \
    ../shell/PageDescriptor.h \
    ../shell/PageRegistry.h \
    ../shell/StatusBar.h \
    ../shell/TitleBar.h \
    ../shell/WindowChromeController.h

SOURCES += \
    ../app/AppContext.cpp \
    ../dialogs/AIAssistDialog.cpp \
    ../dialogs/WorkpieceDeleteDialog.cpp \
    ../dialogs/WorkpieceRenameDialog.cpp \
    ../models/AppStatusModel.cpp \
    ../models/WorkpieceData.cpp \
    ../hardware/HardwareBackendFactory.cpp \
    ../hardware/HardwareCallGuard.cpp \
    ../hardware/HardwareParameterValidator.cpp \
    ../hardware/HardwareSession.cpp \
    ../hardware/StubBackends.cpp \
    ../pages/device_management/DeviceManagementPage.cpp \
    ../pages/ai_assist/AIAssistPage.cpp \
    ../pages/global_params/GlobalParamsPage.cpp \
    ../pages/production_report/ProductionReportPage.cpp \
    ../pages/task_execution/TaskExecutionPage.cpp \
    ../pages/task_execution/TaskExecutionController.cpp \
    ../pages/task_execution/controls/AxisMonitorModel.cpp \
    ../pages/task_execution/controls/RightControlSidebar.cpp \
    ../pages/task_execution/monitor/AlarmModel.cpp \
    ../pages/task_execution/monitor/BottomMonitorPanel.cpp \
    ../pages/task_execution/monitor/IoStateModel.cpp \
    ../pages/task_execution/monitor/LogModel.cpp \
    ../pages/task_execution/SimulationController.cpp \
    ../pages/task_execution/SimulationModelListModel.cpp \
    ../pages/task_execution/overlays/SimulationOverlayModel.cpp \
    ../pages/task_execution/overlays/SimulationOverlays.cpp \
    ../pages/task_execution/WeldTaskController.cpp \
    ../pages/task_execution/WeldTaskModel.cpp \
    ../pages/task_execution/WeldTaskSidebar.cpp \
    ../pages/workpiece_manager/WorkpieceCardView.cpp \
    ../pages/workpiece_manager/WorkpieceCatalogModel.cpp \
    ../pages/workpiece_manager/WorkpieceCategoryModel.cpp \
    ../pages/workpiece_manager/WorkpieceCommandController.cpp \
    ../pages/workpiece_manager/WorkpieceFilterModel.cpp \
    ../pages/workpiece_manager/WorkpieceManagerController.cpp \
    ../pages/workpiece_manager/WorkpieceManagerPage.cpp \
    ../pages/workpiece_preview/WorkpiecePreviewController.cpp \
    ../pages/workpiece_preview/FrameRateSampler.cpp \
    ../pages/workpiece_preview/WorkpiecePreviewPage.cpp \
    ../pages/workpiece_preview/WorkpiecePreviewSidebarPresenter.cpp \
    ../pages/workpiece_preview/WorkpieceViewportOverlay.cpp \
    ../pages/workpiece_preview/WorkpieceViewportPresenter.cpp \
    ../pages/workpiece_preview/rendering/ContinuousSurfaceSelector.cpp \
    ../pages/workpiece_preview/rendering/WorkpieceGeometryScene.cpp \
    ../pages/workpiece_preview/rendering/WorkpieceInteractionController.cpp \
    ../services/AppLogService.cpp \
    ../services/CaptureOverlayService.cpp \
    ../services/ExecutionStateMachine.cpp \
    ../services/GeometryService.cpp \
    ../services/ResourceLocator.cpp \
    ../services/RuntimeEventStore.cpp \
    ../services/StorageServices.cpp \
    ../services/TaskExecutor.cpp \
    ../services/TelemetryService.cpp \
    ../services/ThumbnailService.cpp \
    ../services/TransformService.cpp \
    ../services/WeldTaskService.cpp \
    ../services/WorkpieceDataService.cpp \
    ../services/WorkpieceOperationsService.cpp \
    ../widgets/workpiece/WorkpieceDetailsSidebar.cpp \
    ../rendering/MujocoRuntime.cpp \
    ../pages/workpiece_preview/rendering/GeometryViewport.cpp \
    ../rendering/vtk/VtkRenderScheduler.cpp \
    ../rendering/vtk/VtkViewportBase.cpp \
    ../rendering/vtk/layers/VtkPointCloudLayer.cpp \
    ../rendering/OpenGlSurfaceFormat.cpp \
    ../rendering/MuJoCoScene.cpp \
    ../rendering/SimulationModelService.cpp \
    ../rendering/SimulationSession.cpp \
    ../rendering/SimulationViewport.cpp \
    ../shell/GlobalParamsMenu.cpp \
    ../shell/AIAssistButton.cpp \
    ../shell/MainToolBar.cpp \
    ../shell/MainWindow.cpp \
    ../shell/NavigationController.cpp \
    ../shell/PageRegistry.cpp \
    ../shell/StatusBar.cpp \
    ../shell/TitleBar.cpp \
    ../shell/WindowChromeController.cpp

FORMS += \
    ../pages/device_management/DeviceManagementPage.ui \
    ../pages/ai_assist/AIAssistPage.ui \
    ../pages/global_params/GlobalParamsPage.ui \
    ../pages/production_report/ProductionReportPage.ui \
    ../pages/task_execution/TaskExecutionPage.ui \
    ../pages/task_execution/controls/RightControlSidebar.ui \
    ../pages/task_execution/monitor/BottomMonitorPanel.ui \
    ../pages/task_execution/WeldTaskSidebar.ui \
    ../pages/workpiece_manager/WorkpieceManagerPage.ui \
    ../pages/workpiece_preview/WorkpiecePreviewPage.ui \
    ../widgets/workpiece/WorkpieceDetailsSidebar.ui \
    ../shell/MainWindow.ui
