@echo off
cd /d "%~dp0"
where py >nul 2>nul && (py pbx_collector.py & goto :eof)
where python >nul 2>nul && (python pbx_collector.py & goto :eof)
echo Python is not installed. Install it from https://www.python.org/downloads/ (tick "Add to PATH"), then run this again.
pause
