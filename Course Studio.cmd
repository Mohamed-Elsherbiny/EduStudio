@echo off
setlocal
cd /d "%~dp0" || exit /b 1
where uv >nul 2>&1
if errorlevel 1 (
  echo Install uv from https://docs.astral.sh/uv/ and reopen EduStudio.
  pause
  exit /b 1
)
echo Preparing EduStudio. The first launch downloads Python dependencies.
uv run --locked --no-dev --extra factory --extra classroom edustudio studio --edit
if errorlevel 1 (
  echo EduStudio could not start. Check the message above.
  pause
  exit /b 1
)
