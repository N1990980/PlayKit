@echo off
chcp 65001 >nul
title PlayKit 玩机工具箱
cd /d "%~dp0"
if exist PlayKit.exe (PlayKit.exe) else (python311\python.exe playkit_tui.py)
echo.
pause
