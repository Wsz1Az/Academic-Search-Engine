@echo off
setlocal

REM Start backend and frontend in separate windows.
set PROJECT_ROOT=%~dp0

REM Prefer local venv at .\.venv; fall back to python on PATH.
set PYTHON_EXE=.\.venv\Scripts\python.exe
if not exist "%PYTHON_EXE%" set PYTHON_EXE=python

pushd "%PROJECT_ROOT%"
start "IR Backend" cmd /k "%PYTHON_EXE% "%PROJECT_ROOT%run_backend.py""

pushd "%PROJECT_ROOT%src"
if not exist node_modules (
  npm install
)
start "IR Frontend" cmd /k "npm run dev"
popd

popd
endlocal
