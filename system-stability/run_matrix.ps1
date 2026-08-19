# 系统稳定性压测矩阵运行器
# 对多个 Python 解释器 × 两种模式依次运行 stress_system.py，
# 输出统一到 results/<时间戳>/ 下，并生成 aggregate.json 汇总。
#
# 用法（在 PowerShell 中）：
#   .\system-stability\run_matrix.ps1                       # 首轮：2 轮 × 60 秒 × 4 worker
#   .\system-stability\run_matrix.ps1 -Rounds 5 -Seconds 300   # 长时浸泡
#   .\system-stability\run_matrix.ps1 -Interpreters @("venv") -Modes @("threads")
param(
    [int]$Rounds = 2,
    [int]$Seconds = 60,
    [int]$Workers = 4,
    [int]$Seed = 20260813,
    # 相对项目根的 venv 目录名；系统 python 3.14.0 与 venv314 同版，默认去重跳过。
    [string[]]$Interpreters = @("venv", "venv312", "venv314"),
    [string[]]$Modes = @("threads", "processes")
)

$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
$ts = Get-Date -Format "yyyyMMdd-HHmmss"
$outRoot = Join-Path $PSScriptRoot "results\$ts"
New-Item -ItemType Directory -Force -Path $outRoot | Out-Null
$tool = Join-Path $PSScriptRoot "stress_system.py"

$rows = @()
foreach ($interp in $Interpreters) {
    $py = Join-Path $root "$interp\Scripts\python.exe"
    if (-not (Test-Path $py)) {
        Write-Host "[skip] interpreter not found: $interp ($py)"
        continue
    }
    $ver = (& $py -VV 2>&1 | Out-String).Trim()
    foreach ($mode in $Modes) {
        $cell = Join-Path $outRoot "$interp-$mode"
        New-Item -ItemType Directory -Force -Path $cell | Out-Null
        Set-Content -Path (Join-Path $cell "python-version.txt") -Value $ver -Encoding UTF8
        $log = Join-Path $cell "run.log"
        Write-Host "[run] $interp $mode (rounds=$Rounds seconds=$Seconds workers=$Workers) ..."
        $sw = [System.Diagnostics.Stopwatch]::StartNew()
        & $py $tool --mode $mode --rounds $Rounds --seconds $Seconds `
            --workers $Workers --seed $Seed --out-dir $cell *> $log
        $code = $LASTEXITCODE
        $sw.Stop()
        $verdict = "?"
        $summaryPath = Join-Path $cell "summary.json"
        if (Test-Path $summaryPath) {
            $s = Get-Content $summaryPath -Raw -Encoding UTF8 | ConvertFrom-Json
            $verdict = $s.verdict
        }
        $rows += [pscustomobject]@{
            Interpreter = $interp
            Mode        = $mode
            ExitCode    = $code
            Verdict     = $verdict
            Seconds     = [math]::Round($sw.Elapsed.TotalSeconds, 1)
            Summary     = $summaryPath
        }
        Write-Host "[done] $interp $mode exit=$code verdict=$verdict $([math]::Round($sw.Elapsed.TotalSeconds, 1))s"
    }
}

Write-Host ""
if ($rows.Count -gt 0) {
    $rows | Format-Table -AutoSize | Out-String | Write-Host
    $rows | ConvertTo-Json -Depth 4 | Set-Content (Join-Path $outRoot "aggregate.json") -Encoding UTF8
} else {
    Write-Host "[warn] no cells executed (all interpreters skipped or not found)"
}
Write-Host "[aggregate] $outRoot"
