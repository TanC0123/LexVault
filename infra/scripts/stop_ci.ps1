$ErrorActionPreference = "Continue"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$WslDistro = "Ubuntu"
$WslProject = "/home/tanc/projects/HomeWork-In-School/数据库应用系统课程设计"

Write-Host "[LexVault-CI] 正在停止 WSL2 Inbound Agent、Gitea 与 Jenkins 容器（保留持久化数据卷）..." -ForegroundColor Yellow
wsl -d $WslDistro -e bash -c "sed -i 's/\r$//' '${WslProject}/infra/scripts/stop_ci_wsl.sh' && bash '${WslProject}/infra/scripts/stop_ci_wsl.sh'"
Write-Host "[OK] 本地 CI/CD 服务已停止（主栈与 Staging 服务不受影响）。" -ForegroundColor Green
