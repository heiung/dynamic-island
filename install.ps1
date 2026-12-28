$ErrorActionPreference="Stop"
Set-Location -LiteralPath $PSScriptRoot
$python = python -c 'import sys;print(sys.executable)'
$pythonw = Join-Path (Split-Path $python) 'pythonw.exe'
if(!(Test-Path $pythonw)){throw "pythonw.exe not found"}
if(!(Test-Path .deps\PySide6)){
    & $python -m pip install --only-binary=:all: -r requirements.txt --target .deps
    if($LASTEXITCODE){throw 'Dependencies failed'}
}
$program = Join-Path $PSScriptRoot 'island.py'
$shortcutPath = Join-Path $PSScriptRoot 'Kenamic.lnk'
$fresh = -not (Test-Path -LiteralPath $shortcutPath)
$shell = New-Object -ComObject WScript.Shell
$link = $shell.CreateShortcut($shortcutPath)
$link.TargetPath = $pythonw
$link.Arguments = '"'+$program+'"'
$link.WorkingDirectory = $PSScriptRoot
$link.IconLocation = (Join-Path $PSScriptRoot 'assets/Kenamic.ico') + ',0'
$link.Description = 'Kenamic'
$link.Save()
Copy-Item -LiteralPath $shortcutPath -Destination ([Environment]::GetFolderPath('Programs'))
$mode = if ($fresh) { '--fresh' } else { '--reinstall' }
& $python -B (Join-Path $PSScriptRoot 'autorun.py') $mode
if ($LASTEXITCODE) { Write-Warning 'Could not configure Kenamic in Task Scheduler.' }
Start-Process -FilePath $pythonw -ArgumentList $link.Arguments -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -PassThru | Select-Object Id,ProcessName
