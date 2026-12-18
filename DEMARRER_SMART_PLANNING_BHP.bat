@echo off
cd /d "%~dp0"
if not exist venv\Scripts\python.exe (
  echo Environnement Python absent. Lancez d'abord les commandes de README_INSTALLATION.txt.
  pause
  exit /b 1
)
call venv\Scripts\activate.bat
python manage.py check
if errorlevel 1 pause & exit /b 1
python manage.py runserver
pause
