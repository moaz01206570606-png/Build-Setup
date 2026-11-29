@echo off
setlocal
title Universal Downloader - Installer
set "APP=%LOCALAPPDATA%\UniversalDownloader"

where python >nul 2>nul
if errorlevel 1 goto nopython

mkdir "%APP%" 2>nul
copy /y "%~dp0downloader.py" "%APP%\" >nul

echo Installing libraries...
python -m pip install -U requests yt-dlp

echo Installing aria2 (torrents) and ffmpeg (best video quality)...
winget install -e --id aria2.aria2 --silent --accept-package-agreements --accept-source-agreements
winget install -e --id Gyan.FFmpeg --silent --accept-package-agreements --accept-source-agreements

for /f "delims=" %%i in ('python -c "import sys,os;print(os.path.join(os.path.dirname(sys.executable),'pythonw.exe'))"') do set "PYW=%%i"
powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\Universal Downloader.lnk'); $s.TargetPath='%PYW%'; $s.Arguments='\"%APP%\downloader.py\"'; $s.WorkingDirectory='%APP%'; $s.Save()"

echo.
echo Done! A shortcut "Universal Downloader" is on your Desktop.
echo (If torrents or ffmpeg are not detected, restart Windows once.)
pause
exit /b 0

:nopython
echo Python not found. Installing it with winget...
winget install -e --id Python.Python.3.12 --silent --accept-package-agreements --accept-source-agreements
echo.
echo Python installed. Close this window and run install.bat again.
pause
exit /b 1
