@echo off
setlocal
taskkill /im MaxMobilleKickClipper.exe /f >nul 2>nul
del /q "%USERPROFILE%\Desktop\MaxMobille Kick Live Clipper.lnk" >nul 2>nul
rmdir /s /q "%APPDATA%\Microsoft\Windows\Start Menu\Programs\MaxMobille Kick Live Clipper" >nul 2>nul
reg delete "HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\MaxMobilleKickClipper" /f >nul 2>nul
start "" cmd.exe /c "timeout /t 2 /nobreak >nul & rmdir /s /q \"%LOCALAPPDATA%\Programs\MaxMobille Kick Live Clipper\""
exit /b 0

