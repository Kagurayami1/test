@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%CD%"
set "QT_API=pyside6"

set "PYTHON_EXE=python"
if defined CONDA_PREFIX (
    if exist "%CONDA_PREFIX%\python.exe" set "PYTHON_EXE=%CONDA_PREFIX%\python.exe"
)

"%PYTHON_EXE%" --version >nul 2>nul
if errorlevel 1 (
    echo Python not found. Activate the robot-planning-sim conda environment first:
    echo   conda activate robot-planning-sim
    pause
    exit /b 1
)

echo [09 start] Using:
"%PYTHON_EXE%" -c "import sys; print(sys.executable)"

echo [09 start] Checking runtime dependencies ...
"%PYTHON_EXE%" -c "from welding_app.vtk_support import silence_vtk_output_window; silence_vtk_output_window(); import importlib.util as u; import mujoco, numpy, PySide6; mods=('pyvista','vtk'); missing=[m for m in mods if u.find_spec(m) is None]; import sys; sys.exit(1 if missing else 0)"
if errorlevel 1 (
    echo.
    echo Missing one or more required packages in the current Python environment.
    echo Recommended setup:
    echo   conda activate robot-planning-sim
    echo   cd /d %CD%
    echo   start.bat
    pause
    exit /b 1
)

"%PYTHON_EXE%" main.py
if errorlevel 1 (
    echo.
    echo Startup failed. Make sure the robot-planning-sim conda environment is active.
    pause
)
exit /b %errorlevel%
