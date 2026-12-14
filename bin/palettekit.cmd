@echo off
rem Windows launcher: runs the palettekit Python script next to this file.
rem Set PALETTEKIT_PYTHON to use a specific interpreter (it needs PyYAML).
if defined PALETTEKIT_PYTHON (
  "%PALETTEKIT_PYTHON%" "%~dp0palettekit" %*
) else (
  python "%~dp0palettekit" %*
)
exit /b %ERRORLEVEL%
