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
    # Read Unicode shell link fields directly via IShellLinkW, just like the ZIP tests.
    @'
import sys
from pathlib import Path
sys.path[:0] = [str(Path(".deps").resolve()), str(Path("distribution").resolve())]
from installer import shortcut
dest = Path(sys.argv[1])
link = shortcut(dest / "Kenamic.lnk")
target, args, cwd = link.GetPath(0), link.GetArguments(), link.GetWorkingDirectory()
print(f"Shortcut: {target!r}, {args!r}, cwd={cwd!r}, destination={dest!r}")
assert Path(target).samefile(dest / "runtime/pythonw.exe")
assert Path(cwd).samefile(dest)
assert args.startswith('-B "') and args.endswith('"') and Path(args[4:-1]).samefile(dest / "island.py")
'@ | python - $dest
    if ($LASTEXITCODE) { throw 'Unexpected shortcut' }
}
Invoke-KenamicTestInstall 'offline' 'false'
Invoke-KenamicTestInstall 'clipboard' 'true'
Invoke-KenamicTestInstall '' 'true'
Write-Host 'Inno installation, reinstallation, privacy and shortcuts verified.'
