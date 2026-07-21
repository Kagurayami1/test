# VTK is an external SDK and must match this project's Qt/MinGW ABI.
# Override the repo-local defaults with NEWVISI_VTK_ROOT_RELEASE and
# NEWVISI_VTK_ROOT_DEBUG when using a shared machine installation. The B05
# bootstrap installs the matching managed SDK under dependence/.installed.
NEWVISI_PROJECT_ROOT = $$clean_path($$dirname(_PRO_FILE_)/../..)
NEWVISI_MANAGED_VTK_ROOT = $$clean_path($$NEWVISI_PROJECT_ROOT/dependence/.installed/vtk/9.3.1/mingw_64)

CONFIG(debug, debug|release) {
    NEWVISI_VTK_ROOT = $$(NEWVISI_VTK_ROOT_DEBUG)
    isEmpty(NEWVISI_VTK_ROOT) {
        exists($$NEWVISI_PROJECT_ROOT/build-vtk-install-debug) {
            NEWVISI_VTK_ROOT = $$NEWVISI_PROJECT_ROOT/build-vtk-install-debug
        } else:exists($$NEWVISI_MANAGED_VTK_ROOT) {
            NEWVISI_VTK_ROOT = $$NEWVISI_MANAGED_VTK_ROOT
        } else {
            NEWVISI_VTK_ROOT = $$NEWVISI_PROJECT_ROOT/build-vtk-install
        }
    }
} else {
    NEWVISI_VTK_ROOT = $$(NEWVISI_VTK_ROOT_RELEASE)
    isEmpty(NEWVISI_VTK_ROOT) {
        exists($$NEWVISI_MANAGED_VTK_ROOT) {
            NEWVISI_VTK_ROOT = $$NEWVISI_MANAGED_VTK_ROOT
        } else {
            NEWVISI_VTK_ROOT = $$NEWVISI_PROJECT_ROOT/build-vtk-install
        }
    }
}

!exists($$NEWVISI_VTK_ROOT/include/vtk-9.3/QVTKOpenGLNativeWidget.h) {
    error("Task 14 requires a Qt 6/MinGW VTK 9.3 SDK. Set NEWVISI_VTK_ROOT_RELEASE or NEWVISI_VTK_ROOT_DEBUG.")
}

NEWVISI_VTK_RUNTIME_DIR = $$clean_path($$NEWVISI_VTK_ROOT/bin)
!exists($$NEWVISI_VTK_RUNTIME_DIR/libvtkCommonCore-9.3.dll) {
    error("Task 14 requires the VTK runtime DLLs under $$NEWVISI_VTK_RUNTIME_DIR.")
}

INCLUDEPATH += $$NEWVISI_VTK_ROOT/include/vtk-9.3
DEPENDPATH += $$NEWVISI_VTK_ROOT/include/vtk-9.3

# The VTK SDK is still linked through DLL import libraries below. The
# *_STATIC_DEFINE values only disable MinGW's noisy dllimport annotations in
# VTK inline headers; MinGW resolves the DLL symbols through the import libs.
DEFINES += \
    MINGW_HAS_SECURE_API=1 \
    KISSFFT_DLL_IMPORT=1 \
    kiss_fft_scalar=double \
    VTKCOMMONCORE_STATIC_DEFINE \
    VTKCOMMONDATAMODEL_STATIC_DEFINE \
    VTKCOMMONEXECUTIONMODEL_STATIC_DEFINE \
    VTKCOMMONMATH_STATIC_DEFINE \
    VTKCOMMONMISC_STATIC_DEFINE \
    VTKCOMMONTRANSFORMS_STATIC_DEFINE \
    VTKFILTERSCORE_STATIC_DEFINE \
    VTKFILTERSGENERAL_STATIC_DEFINE \
    VTKFILTERSSOURCES_STATIC_DEFINE \
    VTKGUISUPPORTQT_STATIC_DEFINE \
    VTKIMAGINGCORE_STATIC_DEFINE \
    VTKINTERACTIONSTYLE_STATIC_DEFINE \
    VTKINTERACTIONWIDGETS_STATIC_DEFINE \
    VTKIOIMAGE_STATIC_DEFINE \
    VTKRENDERINGANNOTATION_STATIC_DEFINE \
    VTKRENDERINGCONTEXT2D_STATIC_DEFINE \
    VTKRENDERINGCORE_STATIC_DEFINE \
    VTKRENDERINGFREETYPE_STATIC_DEFINE \
    VTKRENDERINGHYPERTREEGRID_STATIC_DEFINE \
    VTKRENDERINGOPENGL2_STATIC_DEFINE \
    VTKRENDERINGUI_STATIC_DEFINE

LIBS += \
    -L$$NEWVISI_VTK_ROOT/lib \
    -lvtkGUISupportQt-9.3 \
    -lvtkInteractionWidgets-9.3 \
    -lvtkRenderingAnnotation-9.3 \
    -lvtkInteractionStyle-9.3 \
    -lvtkRenderingOpenGL2-9.3 \
    -lvtkRenderingHyperTreeGrid-9.3 \
    -lvtkRenderingUI-9.3 \
    -lvtkglew-9.3 \
    -lopengl32 \
    -lvtkRenderingContext2D-9.3 \
    -lvtkRenderingFreeType-9.3 \
    -lvtkIOImage-9.3 \
    -lvtkImagingCore-9.3 \
    -lvtkRenderingCore-9.3 \
    -lvtkFiltersSources-9.3 \
    -lvtkFiltersGeneral-9.3 \
    -lvtkFiltersCore-9.3 \
    -lvtkCommonExecutionModel-9.3 \
    -lvtkCommonDataModel-9.3 \
    -lvtkCommonTransforms-9.3 \
    -lvtkCommonMisc-9.3 \
    -lvtkCommonMath-9.3 \
    -lvtkCommonCore-9.3 \
    -lvtksys-9.3 \
    -lvtkkissfft-9.3 \
    -lws2_32 \
    -lpsapi \
    -lgdi32

# Linking against the VTK import libraries is not enough on Windows: the
# executable also needs VTK's direct and transitive runtime DLLs beside it.
# Make every SDK DLL a tracked build output so a normal incremental build also
# restores a DLL that was removed from the executable directory. This keeps Qt
# Creator and command-line runs independent from the VTK SDK's PATH entry.
win32:equals(NEWVISI_DEPLOY_VTK_RUNTIME, true) {
    NEWVISI_VTK_RUNTIME_DLLS = $$files($$NEWVISI_VTK_RUNTIME_DIR/*.dll, true)

    newvisi_vtk_runtime_copy.name = Deploying VTK runtime ${QMAKE_FILE_BASE}${QMAKE_FILE_EXT}
    newvisi_vtk_runtime_copy.input = NEWVISI_VTK_RUNTIME_DLLS
    newvisi_vtk_runtime_copy.output = $$DESTDIR/${QMAKE_FILE_BASE}${QMAKE_FILE_EXT}
    newvisi_vtk_runtime_copy.commands = $$QMAKE_COPY ${QMAKE_FILE_IN} ${QMAKE_FILE_OUT}
    newvisi_vtk_runtime_copy.CONFIG += no_link target_predeps
    QMAKE_EXTRA_COMPILERS += newvisi_vtk_runtime_copy
}
