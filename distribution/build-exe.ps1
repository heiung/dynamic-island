param([string]$Source)
$ErrorActionPreference='Stop'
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
& "$env:windir\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:winexe /platform:x64 /codepage:65001 /optimize+ /win32icon:Kenamic.ico "/out:$src\Kenamic.exe" distribution\Kenamic.cs
if($LASTEXITCODE){throw 'Compilation failed'}
& $compiler /Q "/DAppSource=$src" "$PSScriptRoot\Kenamic.iss"
if($LASTEXITCODE){throw 'Setup build failed'}
Get-Item -LiteralPath "$root\dist\Kenamic-Setup.exe" | Select-Object FullName,Length
