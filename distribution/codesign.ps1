param([Parameter(Mandatory)][string[]]$Paths, [switch]$RequireTrusted)
$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent $PSScriptRoot
$cert = $null

if ($env:KENAMIC_CODESIGN_THUMBPRINT) {
    $thumb = $env:KENAMIC_CODESIGN_THUMBPRINT.Trim().Replace(' ', '')
    $cert = Get-ChildItem Cert:\CurrentUser\My\$thumb, Cert:\LocalMachine\My\$thumb -ErrorAction SilentlyContinue | Select-Object -First 1
    if (!$cert) {
        throw "Code signing certificate not found for thumbprint: $thumb"
    }
} elseif ($RequireTrusted) {
    throw 'Set KENAMIC_CODESIGN_THUMBPRINT before signing a release.'
} else {
    $cert = Get-ChildItem Cert:\CurrentUser\My -CodeSigningCert -ErrorAction SilentlyContinue |
        Where-Object { $_.Subject -like 'CN=Kenamic*' -and $_.NotAfter -gt (Get-Date).AddDays(7) } |
        Sort-Object NotAfter -Descending |
        Select-Object -First 1
}

if (!$cert) {
    $cert = New-SelfSignedCertificate `
        -Type CodeSigningCert `
        -Subject 'CN=Kenamic, O=Kenamic, L=Hanoi, C=VN' `
        -FriendlyName 'Kenamic Authenticode Signing' `
        -CertStoreLocation 'Cert:\CurrentUser\My' `
        -KeyAlgorithm RSA `
        -KeyLength 3072 `
        -HashAlgorithm SHA256 `
        -NotAfter (Get-Date).AddYears(5)
    Write-Host ("Created local Authenticode cert: {0} ({1})" -f $cert.Subject, $cert.Thumbprint) -ForegroundColor Cyan
}

if ($RequireTrusted -and ($cert.Subject -eq $cert.Issuer -or !$cert.HasPrivateKey)) {
    throw 'Release signing requires a CA-issued certificate with a private key.'
}

$distDir = Join-Path $root 'dist'
New-Item -ItemType Directory -Path $distDir -Force | Out-Null
$cerOut = Join-Path $distDir 'Kenamic-CodeSigning.cer'
Export-Certificate -Cert $cert -FilePath $cerOut -Force | Out-Null

foreach ($p in $Paths) {
    $file = (Resolve-Path -LiteralPath $p).Path
    $sig = $null
    try {
        $sig = Set-AuthenticodeSignature -FilePath $file -Certificate $cert -HashAlgorithm SHA256 -TimestampServer 'http://timestamp.digicert.com' -ErrorAction Stop
    } catch {
        if ($RequireTrusted) { throw }
        Write-Warning "Timestamp server unavailable; signing without RFC 3161 timestamp: $file"
        $sig = Set-AuthenticodeSignature -FilePath $file -Certificate $cert -HashAlgorithm SHA256
    }
    if (!$RequireTrusted -and $sig.Status -eq 'UnknownError' -and $sig.StatusMessage -match 'timestamp') {
        $sig = Set-AuthenticodeSignature -FilePath $file -Certificate $cert -HashAlgorithm SHA256
    }
    $check = Get-AuthenticodeSignature -FilePath $file
    if ($check.SignerCertificate.Thumbprint -ne $cert.Thumbprint -or $check.Status -in @('NotSigned', 'HashMismatch')) {
        throw "Authenticode signing failed for $file (status=$($check.Status), msg=$($check.StatusMessage))"
    }
    $ts = if ($check.TimeStamperCertificate) { $check.TimeStamperCertificate.Subject } else { 'none' }
    if ($check.Status -ne 'Valid' -or !$check.TimeStamperCertificate -or $cert.Subject -eq $cert.Issuer) {
        $message = "Local build only. Authenticode status=$($check.Status), TSA=$ts. $($check.StatusMessage)"
        if ($RequireTrusted) { throw $message }
        Write-Warning $message
        continue
    }
    Write-Host ("Signed: {0} | Status={1} | Thumb={2} | TSA={3}" -f (Split-Path $file -Leaf), $check.Status, $check.SignerCertificate.Thumbprint, $ts) -ForegroundColor Green
}
