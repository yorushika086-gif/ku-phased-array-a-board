@echo off
cd /d "%~dp0"
python arw_config_tool.py
if errorlevel 1 pause
