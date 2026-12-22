@echo off
chcp 65001 >nul
title LexVault 一键启动器
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0infra\scripts\launch_lexvault.ps1"
pause
