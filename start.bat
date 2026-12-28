@echo off
rem Sets everything up on first run and starts the server.
cd /d "%~dp0"
if exist .venv\ready goto start
where uv >nul 2>nul
if not errorlevel 1 (
  uv venv --clear -p 3.12 .venv || goto error
  uv pip install -p .venv -r requirements.txt || goto error
) else (
  py -3.12 -m venv --clear .venv || goto error
  .venv\Scripts\python -m pip install -r requirements.txt || goto error
)
echo ok> .venv\ready
:start
.venv\Scripts\python manage.py start %*
pause
exit /b
:error
echo.
echo Setup failed. Python 3.12 (python.org) or uv (astral.sh/uv) is required.
pause
exit /b 1
