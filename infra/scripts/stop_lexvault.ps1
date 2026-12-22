$ErrorActionPreference = "Continue"
$WslProject = "/home/tanc/projects/HomeWork-In-School/数据库应用系统课程设计"

Write-Host "[LexVault] 正在停止 Java / Python / React 后台服务（保留 PostgreSQL 与 Redis 容器数据）..." -ForegroundColor Yellow
wsl -e bash -c "sed -i 's/\r$//' '${WslProject}/infra/scripts/stop_all_wsl.sh' && bash '${WslProject}/infra/scripts/stop_all_wsl.sh'"
Write-Host "[OK] 应用服务已全部停止。" -ForegroundColor Green
