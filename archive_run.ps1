# archive_run.ps1
# 사용법: .\archive_run.ps1                → data\archive\run_20260708_153000\ 로 백업
#         .\archive_run.ps1 ollama_pilot  → data\archive\ollama_pilot_20260708_153000\ 로 백업
#
# data/outputs/ 바로 아래에 있는 "파일들"(구버전 방식의 평평한 결과물)을
# data/archive/<이름>_<타임스탬프>/ 폴더로 이동시킨다.
# run_YYYYMMDD_* 형태의 하위 폴더(신버전 run_pilot.py가 만드는 폴더)는 건드리지 않는다.
# 도구 캐시(raw_tool_cache.json)도 당시 상태 기록용으로 함께 "복사"해 둔다.

param(
    [string]$Tag = "run"
)

$timestamp  = Get-Date -Format "yyyyMMdd_HHmmss"
$outputDir  = "data\outputs"
$archiveDir = "data\archive\${Tag}_${timestamp}"

# 아카이브할 파일이 있는지 먼저 확인
$files = Get-ChildItem -Path $outputDir -File -ErrorAction SilentlyContinue
if (-not $files) {
    Write-Host "data/outputs/ 바로 아래에 아카이브할 파일이 없습니다. (run_* 폴더는 대상이 아님)"
    exit 0
}

New-Item -ItemType Directory -Path $archiveDir -Force | Out-Null

# 1) outputs 바로 아래의 파일들을 이동
foreach ($f in $files) {
    Move-Item -Path $f.FullName -Destination $archiveDir
    Write-Host "이동: $($f.Name) -> $archiveDir"
}

# 2) 도구 캐시는 삭제하면 안 되므로(다음 실험에서 재사용) 복사만
$cache = "data\raw_tool_cache.json"
if (Test-Path $cache) {
    Copy-Item -Path $cache -Destination (Join-Path $archiveDir "raw_tool_cache_snapshot.json")
    Write-Host "복사: raw_tool_cache.json -> raw_tool_cache_snapshot.json (캐시 원본은 유지)"
}

Write-Host ""
Write-Host "아카이브 완료: $archiveDir"