# Only use the disposable GitHub VM. Inno registers a real per-user installation.
if ($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_ENVIRONMENT -ne 'github-hosted') { throw 'CI only' }
$ErrorActionPreference = 'Stop'
$dest = Join-Path $env:RUNNER_TEMP 'Thử Kenamic'
$setup = (Resolve-Path 'dist\Kenamic-Setup.exe').Path
function Invoke-KenamicTestInstall([string]$Tasks, [string]$Expected) {
    $argsList = @('/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/NOLAUNCH=1',"/DIR=""$dest""","/TASKS=""$Tasks""")
    $proc = Start-Process -FilePath $setup -ArgumentList $argsList -WindowStyle Hidden -Wait -PassThru
    if ($proc.ExitCode) { throw "Inno exit $($proc.ExitCode)" }
    $prefs = Get-Content -LiteralPath "$dest\preferences.ini"
    if ($prefs -notcontains "history=$Expected") { throw 'Unexpected Clipboard preference' }
    if ($prefs -notcontains 'checkUpdates=false' -or $prefs -notcontains 'location_consent=deny') { throw 'Offline preference not preserved' }
    $link = (New-Object -ComObject WScript.Shell).CreateShortcut("$dest\Kenamic.lnk")
    if ($link.TargetPath -ne "$dest\runtime\pythonw.exe" -or $link.Arguments -ne "-B ""$dest\island.py""" -or $link.WorkingDirectory -ne $dest) {
        throw 'Unexpected shortcut'
    }
}
Invoke-KenamicTestInstall 'offline' 'false'
Invoke-KenamicTestInstall 'clipboard' 'true'
Invoke-KenamicTestInstall '' 'true'
Write-Host 'Inno installation, reinstallation, privacy and shortcuts verified.'
