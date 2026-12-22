$ErrorActionPreference = "Continue"

$RootDir = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).ProviderPath
$ComposeFile = Join-Path $RootDir "infra\docker-compose.yml"
$WslProject = "/home/tanc/projects/HomeWork-In-School/数据库应用系统课程设计"

Write-Host "==================================================================" -ForegroundColor Cyan
Write-Host "  LexVault 一键全栈启动器（PostgreSQL 17 + Redis 7 + Java + AI + Web）" -ForegroundColor Yellow
Write-Host "==================================================================" -ForegroundColor Cyan

# 1. Ensure Docker Desktop is running
Write-Host "`n[1/5] 检查 Docker Desktop 状态..." -ForegroundColor White
docker info --format "{{.ServerVersion}}" 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) {
    Write-Host "  Docker Desktop 未运行，正在自动启动，请稍候 15~40 秒..." -ForegroundColor Yellow
    if (Test-Path "C:\Program Files\Docker\Docker\Docker Desktop.exe") {
        Start-Process "C:\Program Files\Docker\Docker\Docker Desktop.exe"
    }
    $dockerOk = $false
    for ($i = 0; $i -lt 45; $i++) {
        Start-Sleep -Seconds 2
        docker info --format "{{.ServerVersion}}" 2>$null | Out-Null
        if ($LASTEXITCODE -eq 0) { $dockerOk = $true; break }
    }
    if (-not $dockerOk) {
        Write-Host "  [失败] Docker Desktop 启动超时，请手动打开 Docker Desktop 等左下角变绿后重试！" -ForegroundColor Red
        exit 1
    }
}
Write-Host "  [OK] Docker 引擎已就绪。" -ForegroundColor Green

# 2. Boot PostgreSQL 17 + Redis 7
Write-Host "`n[2/5] 启动 PostgreSQL 17 (5432) 与 Redis 7 (16379)..." -ForegroundColor White
docker compose -f $ComposeFile up -d --wait
if ($LASTEXITCODE -ne 0) {
    Write-Host "  [失败] Docker Compose 启动失败，请检查容器状态。" -ForegroundColor Red
    exit 1
}
Write-Host "  [OK] 数据库与 Redis 均 Healthy。" -ForegroundColor Green

# 3. Pick Java port (8080 if free, else 18080)
$JavaPort = 8080
$portInUse = Get-NetTCPConnection -LocalPort 8080 -State Listen -ErrorAction SilentlyContinue
if ($portInUse) {
    Write-Host "  [提示] 检测到 8080 端口被占用，Java 自动切换至 18080 端口。" -ForegroundColor Yellow
    $JavaPort = 18080
}

# 4. Launch Java + Python + Frontend inside WSL
Write-Host "`n[3/5] 在 WSL Ubuntu 中拉起 Java (:$JavaPort) / Python AI (:8000) / React (:5173)..." -ForegroundColor White
wsl -e bash -c "sed -i 's/\r$//' '${WslProject}/infra/scripts/start_all_wsl.sh' '${WslProject}/infra/scripts/stop_all_wsl.sh' && bash '${WslProject}/infra/scripts/start_all_wsl.sh' ${JavaPort}"

# 5. Wait for all 3 HTTP services
Write-Host "`n[4/5] 等待三端服务健康就绪（首次编译 Java 约需 15~30 秒）..." -ForegroundColor White
$targets = @(
    @{ Name = "Python AI (:8000)"; Url = "http://127.0.0.1:8000/api/v1/ai/health" },
    @{ Name = "React 前端 (:5173)"; Url = "http://127.0.0.1:5173" },
    @{ Name = "Java 核心 (:$JavaPort)"; Url = "http://127.0.0.1:$JavaPort/api/v1/auth/demo-accounts" }
)
$ready = @{}
for ($sec = 0; $sec -lt 90; $sec += 2) {
    foreach ($t in $targets) {
        if (-not $ready[$t.Name]) {
            try {
                $resp = Invoke-WebRequest -Uri $t.Url -UseBasicParsing -TimeoutSec 2 -ErrorAction Stop
                if ($resp.StatusCode -eq 200) {
                    $ready[$t.Name] = $true
                    Write-Host "  [OK] $($t.Name) 已就绪！" -ForegroundColor Green
                }
            } catch {}
        }
    }
    if ($ready.Count -eq $targets.Count) { break }
    Start-Sleep -Seconds 2
}

if ($ready.Count -lt $targets.Count) {
    Write-Host "  [警告] 部分服务尚未响应，可查看 WSL 日志：wsl -e tail -n 40 /tmp/lexvault_java.log" -ForegroundColor Yellow
}

# 6. Run defense preflight & warm up Redis semantic cache
Write-Host "`n[5/5] 执行答辩预热体检脚本 (demo_preflight.py)..." -ForegroundColor White
wsl -e bash -c "cd '${WslProject}' && services/ai-python/.venv/bin/python docs/delivery/scripts/demo_preflight.py --java-url http://127.0.0.1:${JavaPort} --ai-url http://127.0.0.1:8000 --frontend-url http://127.0.0.1:5173"

Write-Host "`n==================================================================" -ForegroundColor Cyan
Write-Host "  全部就绪！正在自动打开浏览器进入 LexVault 演示页面..." -ForegroundColor Green
Write-Host "  • 前端工作台    : http://localhost:5173" -ForegroundColor White
Write-Host "  • Java Swagger  : http://localhost:$JavaPort/swagger-ui.html" -ForegroundColor White
Write-Host "  • Python AI API : http://localhost:8000/docs" -ForegroundColor White
Write-Host "  • 默认密码      : LexVault@2026（登录页可直接点卡片一键登录！）" -ForegroundColor Yellow
Write-Host "  • 停止服务      : 双击根目录 一键停止LexVault.bat" -ForegroundColor Gray
Write-Host "==================================================================" -ForegroundColor Cyan

Start-Process "http://localhost:5173"
