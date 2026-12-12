@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" web_arena\relay_server.py %*
) else if exist "C:\Users\User\Documents\KMUTT_UNI\Workshop\.venv\Scripts\python.exe" (
    "C:\Users\User\Documents\KMUTT_UNI\Workshop\.venv\Scripts\python.exe" web_arena\relay_server.py %*
) else (
    python web_arena\relay_server.py %*
)
pause
