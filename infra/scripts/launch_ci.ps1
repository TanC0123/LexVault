$ErrorActionPreference = "Continue"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$WslDistro = "Ubuntu"
$WslProject = "/home/tanc/projects/HomeWork-In-School/数据库应用系统课程设计"

Write-Host "==================================================================" -ForegroundColor Cyan
Write-Host "  LexVault 本地 CI/CD 一键启动器 (Gitea :13000 + Jenkins :18090)" -ForegroundColor Yellow
Write-Host "==================================================================" -ForegroundColor Cyan

docker info --format "{{.ServerVersion}}" 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) {
    Write-Host "  Docker Desktop 未运行，请先启动 Docker Desktop 后重试！" -ForegroundColor Red
    exit 1
}

wsl -d $WslDistro -e bash -c "sed -i 's/\r$//' '${WslProject}/infra/scripts/start_ci_wsl.sh' '${WslProject}/infra/scripts/stop_ci_wsl.sh' '${WslProject}/infra/scripts/deploy_lexvault_safe.sh' && bash '${WslProject}/infra/scripts/start_ci_wsl.sh'"
if ($LASTEXITCODE -ne 0) {
    Write-Host "`n[失败] 本地 CI/CD 启动未完成，请检查上方输出日志。" -ForegroundColor Red
    exit 1
}

Write-Host "`n==================================================================" -ForegroundColor Cyan
Write-Host "  本地 CI/CD 已全部就绪（零 docker.sock · 仅 127.0.0.1 暴露）" -ForegroundColor Green
Write-Host "  • Gitea 代码托管  : http://127.0.0.1:13000 (lexvault / LexVaultCI@2026)" -ForegroundColor White
Write-Host "  • Jenkins 流水线  : http://127.0.0.1:18090 (lexvault-admin / LexVaultCI@2026)" -ForegroundColor White
Write-Host "  • 停止本地 CI     : 双击根目录 一键停止CI.bat" -ForegroundColor Gray
Write-Host "==================================================================" -ForegroundColor Cyan
Start-Process "http://127.0.0.1:18090/job/LexVault-QA-Gate/"
