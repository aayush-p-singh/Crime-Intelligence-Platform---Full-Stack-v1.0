param([switch]$WithTests)
$ErrorActionPreference = 'Stop'
$RecoveryRepository = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$RecoveryLocal = Join-Path $RecoveryRepository '.recovery-local'
$RecoveryLock = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'toolchain-lock.json') -Raw | ConvertFrom-Json
New-Item -ItemType Directory -Force -Path (Join-Path $RecoveryLocal 'downloads'),(Join-Path $RecoveryLocal 'tools') | Out-Null
foreach ($RecoveryName in @('uv','jdk','neo4j')) {
    $RecoveryItem = $RecoveryLock.$RecoveryName
    $RecoveryArchive = Join-Path $RecoveryLocal "downloads\$RecoveryName.zip"
    if (-not (Test-Path -LiteralPath $RecoveryArchive)) {
        Invoke-WebRequest -Uri $RecoveryItem.url -OutFile $RecoveryArchive -UseBasicParsing
    }
    if ((Get-FileHash -LiteralPath $RecoveryArchive -Algorithm SHA256).Hash.ToLowerInvariant() -ne $RecoveryItem.sha256) {
        throw "Publisher archive checksum mismatch: $RecoveryName"
    }
    $RecoveryTools = Join-Path $RecoveryLocal "tools\$RecoveryName"
    if (-not (Test-Path -LiteralPath $RecoveryTools)) {
        Expand-Archive -LiteralPath $RecoveryArchive -DestinationPath $RecoveryTools
    }
}
$RecoveryUv = Join-Path $RecoveryLocal 'tools\uv\uv.exe'
$RecoveryOldPythonDir = $env:UV_PYTHON_INSTALL_DIR
$RecoveryOldCacheDir = $env:UV_CACHE_DIR
try {
    $env:UV_PYTHON_INSTALL_DIR = Join-Path $RecoveryLocal 'python'
    $env:UV_CACHE_DIR = Join-Path $RecoveryLocal 'uv-cache'
    & $RecoveryUv python install 3.12.10 --no-bin --no-registry
    if ($LASTEXITCODE -ne 0) { throw 'Managed Python installation failed' }
    $RecoveryPython = Join-Path $RecoveryLocal 'env\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $RecoveryPython)) {
        & $RecoveryUv venv (Join-Path $RecoveryLocal 'env') --python 3.12.10 --managed-python --seed
        if ($LASTEXITCODE -ne 0) { throw 'Recovery environment creation failed' }
    }
    $RecoveryRequirements = if ($WithTests) { 'requirements-test.lock' } else { 'requirements-runtime.lock' }
    & $RecoveryUv pip sync --python $RecoveryPython --require-hashes (Join-Path $PSScriptRoot $RecoveryRequirements)
    if ($LASTEXITCODE -ne 0) { throw 'Hash-locked dependency installation failed' }
    Write-Output 'Project-local recovery toolchain ready. Global Java, PATH and registry unchanged.'
} finally {
    $env:UV_PYTHON_INSTALL_DIR = $RecoveryOldPythonDir
    $env:UV_CACHE_DIR = $RecoveryOldCacheDir
}
