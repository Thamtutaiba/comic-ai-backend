@echo off
echo ========================================
echo  Try Different Scale Modes
echo ========================================
echo.

set FILE_PATH=C:\Gunny1\LauncherNe\LauncherGHU.ControlsForm\PlayGame.cs

if not exist "%FILE_PATH%" (
    echo ERROR: File not found!
    pause
    exit /b 1
)

echo Current file: %FILE_PATH%
echo.
echo Available Scale Modes:
echo.
echo   [0] ShowAll    - Scale đều, giữ tỷ lệ (có viền đen)
echo   [1] NoBorder   - Fill màn hình (có thể bị crop)
echo   [2] ExactFit   - Stretch full (hiện tại - bị méo)
echo   [3] NoScale    - Không scale (SẮC NÉT NHẤT - khuyến nghị)
echo.
echo ========================================
echo.

set /p SCALE_MODE="Chọn Scale Mode (0-3): "

if "%SCALE_MODE%"=="" (
    echo Invalid input!
    pause
    exit /b 1
)

if %SCALE_MODE% LSS 0 (
    echo Invalid scale mode!
    pause
    exit /b 1
)

if %SCALE_MODE% GTR 3 (
    echo Invalid scale mode!
    pause
    exit /b 1
)

echo.
echo Creating backup...
copy "%FILE_PATH%" "%FILE_PATH%.scale_backup_%date:~-4,4%%date:~-10,2%%date:~-7,2%" >nul

echo Applying ScaleMode = %SCALE_MODE%...
powershell -Command "(Get-Content '%FILE_PATH%') -replace 'FlashProperty_ScaleMode = \d;', 'FlashProperty_ScaleMode = %SCALE_MODE%;' | Set-Content '%FILE_PATH%'"

echo.
echo ========================================
echo  Scale Mode Changed!
echo ========================================
echo.
echo New setting: FlashProperty_ScaleMode = %SCALE_MODE%
echo.
echo Next steps:
echo   1. Rebuild launcher (run build_launcher.bat)
echo   2. Test the game
echo   3. If still blurry, try another scale mode
echo.
echo ========================================
echo.

set /p BUILD_NOW="Do you want to build now? (Y/N): "
if /i "%BUILD_NOW%"=="Y" (
    echo.
    echo Building launcher...
    call "%~dp0build_launcher.bat"
)

pause
