@echo off
setlocal
set "DNA=D:\DNA\DNA_flyme\decomp"
set "BK=E:\k70p\nr_native\backup"

echo Restoring original framework.jar, telephony-common.jar, meizu-telephony-common.jar, caches, and config tables to %DNA% ...
xcopy /Y /I /S "%BK%\*" "%DNA%\" >nul
if errorlevel 1 (
    echo [ERROR] Restore failed!
    exit /b 1
)
echo [OK] Restored all 28 original files from %BK% to %DNA%.
endlocal
