@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" python_cv\hand_tracker.py %*
) else if exist "C:\Users\User\Documents\KMUTT_UNI\Workshop\.venv\Scripts\python.exe" (
    "C:\Users\User\Documents\KMUTT_UNI\Workshop\.venv\Scripts\python.exe" python_cv\hand_tracker.py %*
) else (
    python python_cv\hand_tracker.py %*
)
pause
