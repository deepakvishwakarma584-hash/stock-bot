@echo off
rem Put your keys below. Never upload this file to GitHub.
set TELEGRAM_TOKEN=paste-token-here
set TELEGRAM_CHAT_ID=paste-chat-id-here
set GEMINI_API_KEY=
cd /d "%~dp0"
python -m pip install yfinance tzdata matplotlib
:run
python tracker.py
echo Restarting in 30 seconds. Close this window to stop.
timeout /t 30
goto run
