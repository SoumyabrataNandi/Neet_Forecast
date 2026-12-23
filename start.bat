@echo off
cd /d "%~dp0"
python -m pip install -q -r requirements-local.txt || (echo Could not install the requirements. Is Python 3.12+ installed? & pause & exit /b 1)
start "" cmd /c "timeout /t 6 >nul & start http://127.0.0.1:8137/app"
python -X utf8 -m uvicorn neet.app:app --port 8137
pause
