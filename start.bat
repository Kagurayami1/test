@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%CD%"
set "QT_API=pyside6"

set "PYTHON_EXE=python"
if exist "%CD%\.venv\Scripts\python.exe" set "PYTHON_EXE=%CD%\.venv\Scripts\python.exe"
if defined CONDA_PREFIX (
    if not exist "%CD%\.venv\Scripts\python.exe" (
        if exist "%CONDA_PREFIX%\python.exe" set "PYTHON_EXE=%CONDA_PREFIX%\python.exe"
    )
)

"%PYTHON_EXE%" --version >nul 2>nul
if errorlevel 1 (
    echo Python not found. Create .venv first or activate the robot-planning-sim environment:
    echo   D:\miniconda\envs\robot-planning-sim\python.exe -m venv --system-site-packages .venv
    pause
    exit /b 1
)

echo [09 start] Using:
"%PYTHON_EXE%" -c "import sys; print(sys.executable)"

for /f "usebackq delims=" %%P in (`"%PYTHON_EXE%" -c "import sys; print(sys.base_prefix)"`) do set "PYTHON_BASE=%%P"
if exist "%PYTHON_BASE%\Library\bin" set "PATH=%PYTHON_BASE%\Library\bin;%PATH%"
if exist "%PYTHON_BASE%\Library\lib\qt6\bin" set "PATH=%PYTHON_BASE%\Library\lib\qt6\bin;%PATH%"
if exist "%PYTHON_BASE%\Library\lib\qt6\plugins" set "QT_PLUGIN_PATH=%PYTHON_BASE%\Library\lib\qt6\plugins"
if exist "%PYTHON_BASE%\Library\lib\qt6\qml" set "QML2_IMPORT_PATH=%PYTHON_BASE%\Library\lib\qt6\qml"

echo [09 start] Checking runtime dependencies ...
"%PYTHON_EXE%" -c "from welding_app.vtk_support import silence_vtk_output_window; silence_vtk_output_window(); import importlib.util as u; import mujoco, numpy, PySide6; mods=('pyvista','vtk'); missing=[m for m in mods if u.find_spec(m) is None]; import sys; sys.exit(1 if missing else 0)"
if errorlevel 1 (
    echo.
    echo Missing one or more required packages in the current Python environment.
    echo Recommended setup:
    echo   D:\miniconda\envs\robot-planning-sim\python.exe -m venv --system-site-packages .venv
    echo   .venv\Scripts\python.exe -m pytest tests/test_qml_bridge.py -q
    pause
    exit /b 1
)

"%PYTHON_EXE%" main.py
if errorlevel 1 (
    echo.
    echo Startup failed. Make sure .venv exists and has the required packages.
    pause
)
exit /b %errorlevel%
