@echo off
chcp 65001 >nul
title LexVault Launcher
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0infra\scripts\launch_lexvault.ps1"
pause
