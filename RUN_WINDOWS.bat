@echo off
cd /d "%~dp0"
if not exist ".venv" py -m venv .venv
if errorlevel 1 goto failed
call .venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 goto failed
if not exist ".env" copy .env.example .env
findstr /C:"your-groq-api-key" /C:"your-newsapi-key" .env >nul
if not errorlevel 1 (
  echo Add your Groq and NewsAPI keys in the .env file, save it, then run this file again.
  notepad .env
  exit /b 0
)
python -m streamlit run app.py
pause
exit /b 0
:failed
echo Setup failed. Check that Python 3.10+ is installed and the internet is working.
pause
exit /b 1
