@echo off
chcp 65001 >nul
title LexVault Local CI/CD Launcher (Gitea + Jenkins + WSL2 Agent)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0infra\scripts\launch_ci.ps1"
pause
