@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start-drawmentor.ps1" -Restart
start "" "http://127.0.0.1:8011/"
