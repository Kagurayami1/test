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
    echo Python not found. Create .venv first:
    echo   D:\miniconda\envs\robot-planning-sim\python.exe -m venv --system-site-packages .venv
    pause
    exit /b 1
)

echo [QML start] Using:
"%PYTHON_EXE%" -c "import sys; print(sys.executable)"

for /f "usebackq delims=" %%P in (`"%PYTHON_EXE%" -c "import sys; print(sys.base_prefix)"`) do set "PYTHON_BASE=%%P"
if exist "%PYTHON_BASE%\Library\bin" set "PATH=%PYTHON_BASE%\Library\bin;%PATH%"
if exist "%PYTHON_BASE%\Library\lib\qt6\bin" set "PATH=%PYTHON_BASE%\Library\lib\qt6\bin;%PATH%"
if exist "%PYTHON_BASE%\Library\lib\qt6\plugins" set "QT_PLUGIN_PATH=%PYTHON_BASE%\Library\lib\qt6\plugins"
if exist "%PYTHON_BASE%\Library\lib\qt6\qml" set "QML2_IMPORT_PATH=%PYTHON_BASE%\Library\lib\qt6\qml"

"%PYTHON_EXE%" welding_app\qml_app.py
if errorlevel 1 (
    echo.
    echo QML startup failed. Make sure .venv exists and has the required packages.
    pause
)
exit /b %errorlevel%
