# 长期归档工具：把 runs/<run-id> 打包为 zip + SHA-256 清单，供外部存储保存。
#
# 用法（在 PowerShell 中，项目根目录）：
#   .\tools\archive_run.ps1 -RunId formal-20260716-v3
#   .\tools\archive_run.ps1 -RunId formal-20260716-v3 -Destination F:\training-archive
#   .\tools\archive_run.ps1 -Verify -Zip F:\training-archive\formal-20260716-v3-20260819.zip
#
# 输出（位于 -Destination，默认 <项目根>/archives/，已加入 .gitignore）：
#   <run-id>-<时间戳>.zip             # 完整 run 目录内容（除 .training.lock）
#   <run-id>-<时间戳>.manifest.json   # 每个文件的相对路径、大小、SHA-256
#   <run-id>-<时间戳>.zip.sha256      # zip 自身的 SHA-256
#
# 归档只读源目录，不修改 runs/ 中任何文件。归档中 .training.lock 被排除，
# 因为它是 OS 排他锁文件，不属于训练证据。
param(
    [Parameter(Mandatory = $false)]
    [string]$RunId,
    [string]$Destination = "",
    [switch]$Verify,
    [string]$Zip = ""
)

$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent

function Get-RelativeHashManifest([string]$runRoot) {
    $items = Get-ChildItem -LiteralPath $runRoot -Recurse -Force -File |
        Where-Object { $_.Name -ne ".training.lock" }
    $manifest = @()
    foreach ($item in $items) {
        $rel = $item.FullName.Substring($runRoot.Length).TrimStart("\", "/")
        $hash = (Get-FileHash -LiteralPath $item.FullName -Algorithm SHA256).Hash
        $manifest += [pscustomobject]@{
            path = $rel
            size = $item.Length
            sha256 = $hash
        }
    }
    return $manifest
}

if ($Verify) {
    if (-not $Zip) { throw "-Verify 需要同时指定 -Zip <zip路径>" }
    if (-not (Test-Path -LiteralPath $Zip)) { throw "zip 不存在: $Zip" }
    $manifestPath = "$Zip.manifest.json"
    if (-not (Test-Path -LiteralPath $manifestPath)) {
        throw "找不到清单文件: $manifestPath"
    }
    $expected = Get-Content -LiteralPath $manifestPath -Raw -Encoding UTF8 | ConvertFrom-Json
    # 若存在 sidecar，先核对 zip 自身哈希。
    $sidecarPath = "$Zip.sha256"
    if (Test-Path -LiteralPath $sidecarPath) {
        $recorded = (Get-Content -LiteralPath $sidecarPath -Raw).Split(" ")[0].Trim()
        $actualZip = (Get-FileHash -LiteralPath $Zip -Algorithm SHA256).Hash
        if ($recorded -ne $actualZip) {
            Write-Host "[verify] ZIP-HASH-MISMATCH: $Zip"
            exit 3
        }
        Write-Host "[verify] zip 自身 SHA-256 与 sidecar 一致"
    }
    $tmp = Join-Path $env:TEMP ("archive-verify-" + [guid]::NewGuid().ToString("N"))
    try {
        Expand-Archive -LiteralPath $Zip -DestinationPath $tmp
        $fail = 0
        foreach ($entry in $expected.files) {
            $p = Join-Path $tmp $entry.path
            if (-not (Test-Path -LiteralPath $p)) {
                Write-Host "[verify] MISSING: $($entry.path)"
                $fail++
                continue
            }
            $actual = (Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash
            if ($actual -ne $entry.sha256) {
                Write-Host "[verify] HASH-MISMATCH: $($entry.path)"
                $fail++
            }
        }
        if ($fail -eq 0) {
            Write-Host "[verify] OK: $($expected.files.Count) 个文件全部与 manifest 一致"
        } else {
            Write-Host "[verify] FAILED: $fail 处不一致"
            exit 3
        }
    } finally {
        Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue
    }
    exit 0
}

if (-not $RunId) { throw "请指定 -RunId（runs/<run-id>）" }
$runRoot = Join-Path $root "runs\$RunId"
if (-not (Test-Path -LiteralPath $runRoot)) { throw "run 目录不存在: $runRoot" }
$manifestFile = Join-Path $runRoot "manifest.json"
if (-not (Test-Path -LiteralPath $manifestFile)) {
    throw "$RunId 下没有 manifest.json，拒绝归档（不是已提交的训练 run）"
}
$dest = if ($Destination) { $Destination } else { Join-Path $root "archives" }
New-Item -ItemType Directory -Force -Path $dest | Out-Null

$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$zipPath = Join-Path $dest "$RunId-$stamp.zip"
$manifestPath = "$zipPath.manifest.json"
$sidecarPath = "$zipPath.sha256"

Write-Host "[archive] 计算 $runRoot 下所有文件的 SHA-256 ..."
$files = Get-RelativeHashManifest $runRoot
$runManifestHash = (Get-FileHash -LiteralPath $manifestFile -Algorithm SHA256).Hash

$manifestObj = [pscustomobject]@{
    archived_at = (Get-Date).ToString("yyyy-MM-ddTHH:mm:sszzz")
    run_id = $RunId
    source_root = $runRoot
    run_manifest_sha256 = $runManifestHash
    excluded = @(".training.lock")
    file_count = $files.Count
    files = $files
}
$manifestObj | ConvertTo-Json -Depth 4 |
    Set-Content -LiteralPath $manifestPath -Encoding UTF8
Write-Host "[archive] 清单已写入: $manifestPath ($($files.Count) 个文件)"

Write-Host "[archive] 打包 $zipPath ..."
# Compress-Archive 传"文件列表"会拍平目录结构；传顶层"文件+目录混合列表"
# 则条目相对于 run 根目录保留完整结构（已实测）。.training.lock 在此排除。
$entryItems = Get-ChildItem -LiteralPath $runRoot -Force |
    Where-Object Name -ne ".training.lock" |
    ForEach-Object FullName
$zipTmp = "$zipPath.partial.zip"
if (Test-Path -LiteralPath $zipTmp) { Remove-Item -LiteralPath $zipTmp -Force }
Compress-Archive -LiteralPath $entryItems -DestinationPath $zipTmp -CompressionLevel Optimal
Move-Item -LiteralPath $zipTmp -Destination $zipPath -Force
$zipHash = (Get-FileHash -LiteralPath $zipPath -Algorithm SHA256).Hash
Set-Content -LiteralPath $sidecarPath -Value "$zipHash  $(Split-Path $zipPath -Leaf)" -Encoding ASCII

Write-Host "[archive] 完成:"
Write-Host "  zip     : $zipPath"
Write-Host "  manifest: $manifestPath"
Write-Host "  sidecar : $sidecarPath"
Write-Host "  zip SHA-256: $zipHash"
Write-Host ""
Write-Host "校验归档完整性: .\tools\archive_run.ps1 -Verify -Zip `"$zipPath`""
