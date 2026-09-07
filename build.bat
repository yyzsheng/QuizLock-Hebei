@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Creating Python environment...
    python -m venv .venv
)

echo Installing dependencies...
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 exit /b 1

rem Avoid bundling unrelated ICU/UCRT DLLs from other software on PATH.
set "PATH=%CD%\.venv\Scripts;%SystemRoot%\System32;%SystemRoot%"
echo Building QuizLock-Hebei.exe...
".venv\Scripts\python.exe" -m unittest discover -s tests -v
if errorlevel 1 exit /b 1
".venv\Scripts\pyinstaller.exe" --noconfirm --clean --onefile --windowed --name QuizLock-Hebei --add-data "src\question_banks;question_banks" src\main.py
if errorlevel 1 exit /b 1

echo Build complete: dist\QuizLock-Hebei.exe
pause
