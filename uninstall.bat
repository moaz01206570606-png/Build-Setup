@echo off
rmdir /s /q "%LOCALAPPDATA%\UniversalDownloader" 2>nul
del "%USERPROFILE%\Desktop\Universal Downloader.lnk" 2>nul
echo Removed.
pause
