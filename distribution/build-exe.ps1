param(
    [string]$Source,
    [switch]$RequireTrusted,
    [ValidateSet('Local','Launcher','Installer')][string]$Phase='Local'
)
$ErrorActionPreference='Stop'
if ($RequireTrusted -and $Phase -ne 'Local') { throw 'Use local signing or SignPath stages separately' }
if ($Phase -ne 'Local' -and !$Source) { throw 'Staged builds need an explicit source directory' }
if ($RequireTrusted -and !$env:KENAMIC_CODESIGN_THUMBPRINT) {
    throw 'Set KENAMIC_CODESIGN_THUMBPRINT to a trusted code signing certificate for a release build.'
}
$root=Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $root
if(!$Source){
    $archive=Join-Path $root 'dist\Kenamic-Windows11-x64.zip'
    if(!(Test-Path -LiteralPath $archive)){ throw 'Build offline runtime with distribution/build.py first' }
    $stage=Join-Path $root ('dist\exe-'+[guid]::NewGuid().ToString('N').Substring(0,8))
    Expand-Archive -LiteralPath $archive -DestinationPath $stage
    $Source=Join-Path $stage 'Kenamic'
}
$src=(Resolve-Path -LiteralPath $Source).Path
$compiler=Join-Path $env:LOCALAPPDATA 'Programs\Inno Setup 6\ISCC.exe'
if(!(Test-Path -LiteralPath $compiler)){$compiler=Join-Path ([Environment]::GetFolderPath('ProgramFilesX86')) 'Inno Setup 6\ISCC.exe'}
if ($Phase -ne 'Installer') {
    & "$env:windir\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:winexe /platform:x64 /codepage:65001 /optimize+ /win32icon:Kenamic.ico "/out:$src\Kenamic.exe" distribution\Kenamic.cs
    if($LASTEXITCODE){throw 'Compilation failed'}
    if ($Phase -eq 'Launcher') { return }
    & "$PSScriptRoot\codesign.ps1" -Paths "$src\Kenamic.exe" -RequireTrusted:$RequireTrusted
}
if (!(Test-Path -LiteralPath "$src\Kenamic.exe")) { throw 'Build the launcher first' }
& $compiler /Q "/DAppSource=$src" "$PSScriptRoot\Kenamic.iss"
if($LASTEXITCODE){throw 'Setup build failed'}
if ($Phase -eq 'Local') {
    & "$PSScriptRoot\codesign.ps1" -Paths "$root\dist\Kenamic-Setup.exe" -RequireTrusted:$RequireTrusted
}
Get-Item -LiteralPath "$root\dist\Kenamic-Setup.exe" | Select-Object FullName,Length
