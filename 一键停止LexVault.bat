@echo off
chcp 65001 >nul
title LexVault 一键停止器
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0infra\scripts\stop_lexvault.ps1"
pause
