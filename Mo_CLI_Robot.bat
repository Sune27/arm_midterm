@echo off
chcp 65001 >nul
title 6-DOF Robot Arm - CMD/PowerShell CLI
cd /d "%~dp0"
python pc_high_level\main.py
echo.
pause
