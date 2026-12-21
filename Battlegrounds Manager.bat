@echo off
rem Starts the Battlegrounds Manager (portal, achievements, cheats) without a console window.
where pyw >nul 2>nul && (start "" pyw -3 -I "%~dp0BattlegroundsManager\portal_app.pyw" & exit /b)
where pythonw >nul 2>nul && (start "" pythonw -I "%~dp0BattlegroundsManager\portal_app.pyw" & exit /b)
echo Python 3 was not found. Install it from python.org and try again.
pause
