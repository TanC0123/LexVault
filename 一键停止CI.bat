@echo off
chcp 65001 >nul
title LexVault Local CI/CD Stopper
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0infra\scripts\stop_ci.ps1"
pause
