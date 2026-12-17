@echo off
setlocal
cd /d "%~dp0.." || exit /b 1
set "PYTHONPATH=%CD%"
if not exist ".venv-pki\Scripts\python.exe" (
    py -3.12 -m venv .venv-pki || exit /b 1
)
".venv-pki\Scripts\python.exe" -m pip install -r requirements-pki-test.txt google-genai sentence-transformers || exit /b 1
".venv-pki\Scripts\python.exe" -m unittest discover -s tests -v || exit /b 1
".venv-pki\Scripts\python.exe" scripts\pki_acceptance.py
exit /b %errorlevel%
