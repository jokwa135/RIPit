param(
    [string]$Version
)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
if (-not $Version) {
    $Version = (Select-String -Path (Join-Path $Root 'src-tauri\Cargo.toml') -Pattern '^version = "(.+)"').Matches[0].Groups[1].Value
}

$Exe = Join-Path $Root 'src-tauri\target\release\ripit.exe'
if (-not (Test-Path $Exe)) {
    throw "Build release first: cargo build --release --manifest-path src-tauri/Cargo.toml"
}

$Dist = Join-Path $Root 'dist'
$Stage = Join-Path $Dist "ripit-$Version-win-x64"
if (Test-Path $Stage) { Remove-Item -Recurse -Force $Stage }
New-Item -ItemType Directory -Force -Path $Stage | Out-Null

Copy-Item -Force $Exe (Join-Path $Stage 'ripit.exe')
Copy-Item -Force (Join-Path $Root 'README.md') (Join-Path $Stage 'README.md')
Copy-Item -Force (Join-Path $Root 'LICENSE') (Join-Path $Stage 'LICENSE')
Copy-Item -Force (Join-Path $Root 'THIRD_PARTY_NOTICES.md') (Join-Path $Stage 'THIRD_PARTY_NOTICES.md')

$ZipPath = Join-Path $Dist "ripit-$Version-win-x64.zip"
if (Test-Path $ZipPath) { Remove-Item -Force $ZipPath }
Compress-Archive -Path "$Stage\*" -DestinationPath $ZipPath -CompressionLevel Optimal

$Hash = (Get-FileHash -Algorithm SHA256 $ZipPath).Hash.ToLower()
$Size = (Get-Item $ZipPath).Length
$HashLines = @("$Hash  ripit-$Version-win-x64.zip")

$IsccPath = $null
if (Test-Path 'D:\AI\Tools\InnoSetup6\ISCC.exe') {
    $IsccPath = 'D:\AI\Tools\InnoSetup6\ISCC.exe'
} else {
    $cmd = Get-Command iscc -ErrorAction SilentlyContinue
    if ($cmd) { $IsccPath = $cmd.Source }
}

if ($IsccPath) {
    & $IsccPath "-DMyAppVersion=$Version" (Join-Path $Root 'installer\windows\ripit.iss')
    if ($LASTEXITCODE -ne 0) {
        throw "ISCC failed with exit code $LASTEXITCODE"
    }
    $SetupExe = Join-Path $Dist "RIPit-Setup-$Version-x64.exe"
    if (Test-Path $SetupExe) {
        $ExeHash = (Get-FileHash -Algorithm SHA256 $SetupExe).Hash.ToLower()
        $ExeSize = (Get-Item $SetupExe).Length
        $HashLines += "$ExeHash  RIPit-Setup-$Version-x64.exe"
        Write-Output "DIST_SETUP=$SetupExe SIZE=$ExeSize SHA256=$ExeHash"
    }
}

$HashLines | Set-Content -Encoding utf8 (Join-Path $Dist 'SHA256SUMS.txt')
Write-Output "DIST_ZIP=$ZipPath SIZE=$Size SHA256=$Hash"
