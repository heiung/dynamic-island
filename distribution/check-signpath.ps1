param([Parameter(Mandatory)][string]$Path)
$ErrorActionPreference = 'Stop'
$file = Get-Item -LiteralPath $Path
$sig = Get-AuthenticodeSignature -LiteralPath $file.FullName
$version = python -c 'from update_core import VERSION; print(VERSION)'
if (!$version -or $file.VersionInfo.FileVersion.Trim() -ne "$version.0" -or
    $file.VersionInfo.ProductName -ne 'Kenamic' -or $sig.Status -ne 'Valid' -or
    !$sig.TimeStamperCertificate -or $sig.SignerCertificate.Subject -notmatch '(^|, )CN=SignPath Foundation(,|$)') {
    throw "Unexpected product, version, signer, timestamp or trust status for $Path"
}
Write-Host "Verified $($file.Name) $version, $($sig.SignerCertificate.Subject)"
