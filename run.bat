@echo off
REM M26 website - local development launcher (Windows 11)
cd /d "%~dp0"
if not exist .venv (
  python -m venv .venv
)
call .venv\Scripts\activate
pip install -r requirements.txt
REM Local dev only: skip mandatory 2FA for super admins. REMOVE this line in production.
set M26_REQUIRE_MFA=0
echo.
echo Site:  http://127.0.0.1:5000
echo Admin: http://127.0.0.1:5000/admin
echo.
python app.py
pause
