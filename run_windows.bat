@echo off
cd /d "%~dp0"
pip install -r requirements.txt
python mei_mei.py
pause
