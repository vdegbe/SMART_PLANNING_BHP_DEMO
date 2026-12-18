@echo off
cd /d "%~dp0"
if not exist venv\Scripts\python.exe (
  echo Environnement Python absent. Consultez README_INSTALLATION.txt.
  pause
  exit /b 1
)
call venv\Scripts\activate.bat
python manage.py check
python manage.py test
pause
