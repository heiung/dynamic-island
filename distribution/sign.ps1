param([Parameter(Mandatory)][string]$Notes)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
$archive = Get-Item -LiteralPath 'dist\Kenamic-Windows11-x64.zip'
$exe = Get-Item -LiteralPath 'dist\Kenamic-Setup.exe'
$version = python -c 'from update_core import VERSION; print(VERSION)'
if (!$version -or $exe.VersionInfo.FileVersion.Trim() -ne "$version.0") { throw 'Check setup file version' }
$key = [System.Security.Cryptography.CngKey]::Open('HeiuNG.Release.v1')
$signer = [System.Security.Cryptography.ECDsaCng]::new($key)
try {
    $signer.HashAlgorithm = [System.Security.Cryptography.CngAlgorithm]::Sha256
    $info = [ordered]@{
        app='heiung/dynamic-island'
        version=$version
        size=$archive.Length
        sha256=(Get-FileHash -LiteralPath $archive.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
        setupSha256=(Get-FileHash -LiteralPath $exe.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
        notes=$Notes
    }
    $bytes = [Text.Encoding]::UTF8.GetBytes(($info | ConvertTo-Json -Compress))
    $envelope = @{
        payload=[Convert]::ToBase64String($bytes)
        signature=[Convert]::ToBase64String($signer.SignData($bytes))
    }
    $json = $envelope | ConvertTo-Json -Compress
    [IO.File]::WriteAllText((Join-Path $PWD 'dist\update.json'), $json, [Text.UTF8Encoding]::new($false))
    python -c 'from update_core import manifest, Path; print(manifest(Path("dist/update.json").read_bytes())["version"])'
    if ($LASTEXITCODE) { throw 'Release signature verification failed' }
} finally {
    $signer.Dispose()
    $key.Dispose()
}
