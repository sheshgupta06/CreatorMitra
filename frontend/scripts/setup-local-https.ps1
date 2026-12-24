$ErrorActionPreference = "Stop"

$mkcert = Get-Command mkcert -ErrorAction SilentlyContinue
$mkcertPath = if ($mkcert) { $mkcert.Source } else { $null }
if (-not $mkcertPath) {
    $wingetPackages = Join-Path $env:LOCALAPPDATA "Microsoft\WinGet\Packages"
    if (Test-Path -LiteralPath $wingetPackages) {
        $mkcertPath = Get-ChildItem -LiteralPath $wingetPackages -Directory `
            -Filter "FiloSottile.mkcert*" |
            ForEach-Object { Join-Path $_.FullName "mkcert.exe" } |
            Where-Object { Test-Path -LiteralPath $_ } |
            Select-Object -First 1
    }
}
if (-not $mkcertPath) {
    throw "mkcert is required. Install it, then rerun this script."
}

$certDirectory = [System.IO.Path]::GetFullPath(
    (Join-Path $PSScriptRoot "..\certs")
)
$certPath = Join-Path $certDirectory "localhost.pem"
$keyPath = Join-Path $certDirectory "localhost-key.pem"

if (Test-Path -LiteralPath $certDirectory) {
    $existingFiles = @(Get-ChildItem -LiteralPath $certDirectory -Force)
    if ($existingFiles.Count -gt 0) {
        throw "The local certificate directory is not empty. Inspect it before changing certificates."
    }
} else {
    New-Item -ItemType Directory -Path $certDirectory | Out-Null
}

& $mkcertPath -install
if ($LASTEXITCODE -ne 0) {
    throw "mkcert could not install its local development CA into the Windows trust store."
}

& $mkcertPath -cert-file $certPath -key-file $keyPath localhost 127.0.0.1 ::1
if ($LASTEXITCODE -ne 0) {
    throw "mkcert could not generate the localhost certificate."
}

if (-not (Test-Path -LiteralPath $certPath) -or -not (Test-Path -LiteralPath $keyPath)) {
    throw "mkcert did not create both expected certificate files."
}

Write-Output "Local HTTPS certificate created for localhost and loopback addresses."
Write-Output "Certificate files are stored under frontend/certs and excluded from Git."
