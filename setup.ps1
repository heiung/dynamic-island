& {
    $ErrorActionPreference = 'Stop'
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

    if (-not [Environment]::Is64BitOperatingSystem) {
        throw 'Kenamic requires 64-bit Windows 11.'
    }

    function Test-Python314([string]$ExePath) {
        if (-not $ExePath -or -not (Test-Path -LiteralPath $ExePath)) { return $false }
        if ($ExePath -match '\\WindowsApps\\') { return $false }
        $dir = Split-Path -Parent $ExePath
        if (-not (Test-Path -LiteralPath (Join-Path $dir 'pythonw.exe'))) { return $false }
        try {
            $out = & $ExePath -B -c "import sys; print(sys.version_info[:2], sys.maxsize > 2**32)" 2>$null
            if ($LASTEXITCODE -eq 0 -and $out -and ($out.Trim() -eq '(3, 14) True')) {
                return $true
            }
        } catch {
            return $false
        }
        return $false
    }

    function Find-Python314 {
        $candidates = New-Object System.Collections.Generic.List[string]
        $pyLauncher = Get-Command py.exe -ErrorAction SilentlyContinue
        if ($pyLauncher -and $pyLauncher.Source) {
            try {
                $found = & $pyLauncher.Source -3.14 -B -c "import sys; print(sys.executable)" 2>$null
                if ($LASTEXITCODE -eq 0 -and $found) {
                    $candidates.Add($found.Trim())
                }
            } catch {}
        }
        $cmdPy = Get-Command python.exe -ErrorAction SilentlyContinue
        if ($cmdPy -and $cmdPy.Source) {
            $candidates.Add($cmdPy.Source)
        }
        if ($env:LOCALAPPDATA) {
            $candidates.Add((Join-Path $env:LOCALAPPDATA 'Python\pythoncore-3.14-64\python.exe'))
            $pyRoot = Join-Path $env:LOCALAPPDATA 'Python'
            if (Test-Path -LiteralPath $pyRoot) {
                Get-ChildItem -LiteralPath $pyRoot -Directory -Filter 'pythoncore-3.14*' -ErrorAction SilentlyContinue |
                    ForEach-Object { $candidates.Add((Join-Path $_.FullName 'python.exe')) }
            }
            $candidates.Add((Join-Path $env:LOCALAPPDATA 'Programs\Python\Python314\python.exe'))
        }
        if ($env:ProgramFiles) {
            $candidates.Add((Join-Path $env:ProgramFiles 'Python314\python.exe'))
        }
        $seen = @{}
        foreach ($cand in $candidates) {
            if (-not $cand) { continue }
            $key = $cand.ToLowerInvariant()
            if ($seen.ContainsKey($key)) { continue }
            $seen[$key] = $true
            if (Test-Python314 $cand) {
                return (Resolve-Path -LiteralPath $cand).Path
            }
        }
        return $null
    }

    function Refresh-Path {
        $machinePath = [Environment]::GetEnvironmentVariable('Path', 'Machine')
        $userPath = [Environment]::GetEnvironmentVariable('Path', 'User')
        $parts = @()
        if ($machinePath) { $parts += $machinePath }
        if ($userPath) { $parts += $userPath }
        if ($parts.Count -gt 0) {
            $env:Path = ($parts -join ';')
        }
    }

    Write-Host '=== Kenamic Setup (Windows 11 x64) ===' -ForegroundColor Cyan

    if ($env:KENAMIC_TEST_ROOT) {
        $baseRoot = $env:KENAMIC_TEST_ROOT
        $dest = Join-Path $baseRoot 'Programs\Kenamic'
        $programsDir = Join-Path $baseRoot 'Programs'
        $startupDir = Join-Path $baseRoot 'Startup'
        $desktopDir = Join-Path $baseRoot 'Desktop'
        foreach ($d in @($programsDir, $startupDir, $desktopDir)) {
            New-Item -ItemType Directory -Path $d -Force | Out-Null
        }
        Write-Host ("Test root active: " + $baseRoot) -ForegroundColor Yellow
    } else {
        $dest = Join-Path $env:LOCALAPPDATA 'Programs\Kenamic'
        $programsDir = [Environment]::GetFolderPath('Programs')
        $startupDir = [Environment]::GetFolderPath('Startup')
        $desktopDir = [Environment]::GetFolderPath('Desktop')
    }

    Write-Host '[1/6] Checking official Python 3.14 x64...'
    $python = Find-Python314
    if (-not $python) {
        $winget = Get-Command winget.exe -ErrorAction SilentlyContinue
        if (-not $winget) {
            throw 'Python 3.14 x64 not found and winget is unavailable. Please install Python 3.14 x64 from python.org or Microsoft Store, then re-run this command.'
        }
        Write-Host 'Installing Python 3.14 x64 via winget...'
        & $winget.Source install --id Python.Python.3.14 --exact --architecture x64 --accept-source-agreements --accept-package-agreements
        if ($LASTEXITCODE -ne 0) {
            throw "winget failed to install Python 3.14 (exit code $LASTEXITCODE). Please install Python 3.14 x64 from python.org and re-run."
        }
        Refresh-Path
        $python = Find-Python314
        if (-not $python) {
            throw 'Python 3.14 was installed, but could not be located yet. Close and re-open PowerShell, then re-run this command.'
        }
    }
    $pythonw = Join-Path (Split-Path -Parent $python) 'pythonw.exe'
    Write-Host ("Using Python: " + $python)

    Write-Host '[2/6] Stopping existing Kenamic instance in target folder (if running)...'
    $destLower = $dest.ToLowerInvariant()
    Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" -ErrorAction SilentlyContinue |
        Where-Object {
            ($_.CommandLine -and $_.CommandLine.ToLowerInvariant().Contains($destLower)) -or
            ($_.ExecutablePath -and $_.ExecutablePath.ToLowerInvariant().StartsWith($destLower))
        } |
        ForEach-Object {
            Write-Host ("Stopping PID " + $_.ProcessId)
            Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
        }
    Start-Sleep -Milliseconds 400

    $tempDir = Join-Path $env:TEMP ('kenamic-setup-' + [Guid]::NewGuid().ToString('N'))
    $stage = Join-Path $tempDir 'stage'
    New-Item -ItemType Directory -Path $stage -Force | Out-Null

    try {
        Write-Host '[3/6] Downloading latest Kenamic release from GitHub...'
        $release = Invoke-RestMethod -Uri 'https://api.github.com/repos/heiung/dynamic-island/releases/latest' -Headers @{ 'User-Agent' = 'Kenamic-Setup' }
        $zipAsset = $release.assets | Where-Object { $_.name -eq 'Kenamic-Windows11-x64.zip' } | Select-Object -First 1
        $metaAsset = $release.assets | Where-Object { $_.name -eq 'update.json' } | Select-Object -First 1
        if (-not $zipAsset -or -not $metaAsset) {
            throw 'Latest GitHub release is missing required assets.'
        }
        $zipPath = Join-Path $tempDir 'Kenamic-Windows11-x64.zip'
        $metaPath = Join-Path $tempDir 'update.json'
        Invoke-WebRequest -UseBasicParsing -Uri $zipAsset.browser_download_url -OutFile $zipPath -Headers @{ 'User-Agent' = 'Kenamic-Setup' }
        Invoke-WebRequest -UseBasicParsing -Uri $metaAsset.browser_download_url -OutFile $metaPath -Headers @{ 'User-Agent' = 'Kenamic-Setup' }

        if ($zipAsset.digest -and $zipAsset.digest.StartsWith('sha256:')) {
            $localHash = (Get-FileHash -LiteralPath $zipPath -Algorithm SHA256).Hash.ToLowerInvariant()
            $expectedHash = $zipAsset.digest.Substring(7).ToLowerInvariant()
            if ($localHash -ne $expectedHash) {
                throw "ZIP SHA-256 mismatch: $localHash != $expectedHash"
            }
        }

        Write-Host '[4/6] Extracting source files (skipping bundled binaries) and verifying signature...'
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        $allowedTop = @('Kenamic.ico', 'README.md', 'requirements.txt', 'defaults.ini', 'Huong-dan-su-dung.txt')
        $skippedTop = @('installer.py', 'verify.py')
        $zip = [System.IO.Compression.ZipFile]::OpenRead($zipPath)
        try {
            $stageFull = [IO.Path]::GetFullPath($stage) + [IO.Path]::DirectorySeparatorChar
            foreach ($entry in $zip.Entries) {
                if (-not $entry.FullName.StartsWith('Kenamic/') -or $entry.FullName.EndsWith('/')) { continue }
                $rel = $entry.FullName.Substring(8)
                $parts = $rel.Split('/')
                if ($parts | Where-Object { $_ -eq '' -or $_ -eq '.' -or $_ -eq '..' -or $_.Contains('\') -or $_.Contains(':') }) {
                    throw "Invalid archive entry: $($entry.FullName)"
                }
                if ($parts.Length -eq 1) {
                    $name = $parts[0]
                    if ($skippedTop -contains $name) { continue }
                    if (-not ($name.EndsWith('.py') -or ($allowedTop -contains $name))) { continue }
                } else {
                    if ($parts[0] -notin @('extension', 'licenses')) { continue }
                }
                $lowerRel = $rel.ToLowerInvariant()
                if ($lowerRel.EndsWith('.exe') -or $lowerRel.EndsWith('.dll') -or $lowerRel.EndsWith('.pyd')) { continue }
                $outFile = [IO.Path]::GetFullPath((Join-Path $stage ($rel -replace '/', '\')))
                if (-not $outFile.StartsWith($stageFull, [StringComparison]::OrdinalIgnoreCase)) {
                    throw "Archive path escape: $($entry.FullName)"
                }
                $parent = Split-Path -Parent $outFile
                if (-not (Test-Path -LiteralPath $parent)) {
                    New-Item -ItemType Directory -Path $parent -Force | Out-Null
                }
                [System.IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $outFile, $true)
            }
        } finally {
            $zip.Dispose()
        }

        if (-not (Test-Path -LiteralPath (Join-Path $stage 'update_core.py'))) {
            throw 'Missing update_core.py in release archive.'
        }

        $verifyScript = Join-Path $tempDir 'verify_sig.py'
        @'
import os, pathlib, sys
sys.path.insert(0, os.environ["KENAMIC_STAGE"])
import update_core as c
meta = pathlib.Path(os.environ["KENAMIC_VERIFY_META"]).read_bytes()
info = c.manifest(meta)
body = pathlib.Path(os.environ["KENAMIC_VERIFY_ZIP"]).read_bytes()
c.validate(body, info)
print("Verified signed release:", info["version"])
'@ | Set-Content -LiteralPath $verifyScript -Encoding Ascii

        $prevStage = $env:KENAMIC_STAGE
        $prevMeta = $env:KENAMIC_VERIFY_META
        $prevZip = $env:KENAMIC_VERIFY_ZIP
        try {
            $env:KENAMIC_STAGE = $stage
            $env:KENAMIC_VERIFY_META = $metaPath
            $env:KENAMIC_VERIFY_ZIP = $zipPath
            & $python -B $verifyScript
            if ($LASTEXITCODE -ne 0) {
                throw 'Release signature verification failed.'
            }
        } finally {
            $env:KENAMIC_STAGE = $prevStage
            $env:KENAMIC_VERIFY_META = $prevMeta
            $env:KENAMIC_VERIFY_ZIP = $prevZip
        }

        if ((Test-Path -LiteralPath $dest) -and -not (Test-Path -LiteralPath (Join-Path $dest 'island.py'))) {
            $existing = Get-ChildItem -LiteralPath $dest -Force -ErrorAction SilentlyContinue
            if ($existing) {
                throw "Target folder contains unrelated files: $dest"
            }
        }
        $fresh = -not (Test-Path -LiteralPath (Join-Path $dest 'island.py'))
        New-Item -ItemType Directory -Path $dest -Force | Out-Null
        $oldRuntime = Join-Path $dest 'runtime'
        if (Test-Path -LiteralPath $oldRuntime) {
            Remove-Item -LiteralPath $oldRuntime -Recurse -Force
        }

        $oldInvPath = Join-Path $dest 'licenses\package-files.txt'
        $oldInv = New-Object 'System.Collections.Generic.List[string]'
        if (Test-Path -LiteralPath $oldInvPath) {
            Get-Content -LiteralPath $oldInvPath -Encoding UTF8 | ForEach-Object {
                if ($_) { $oldInv.Add($_.Trim()) }
            }
        }
        $newRelSet = New-Object 'System.Collections.Generic.HashSet[string]' ([StringComparer]::OrdinalIgnoreCase)

        Get-ChildItem -LiteralPath $stage -Recurse -File | ForEach-Object {
            $rel = ($_.FullName.Substring($stage.Length + 1)) -replace '\\', '/'
            [void]$newRelSet.Add($rel)
            $dstFile = Join-Path $dest ($rel -replace '/', '\')
            $dstParent = Split-Path -Parent $dstFile
            if (-not (Test-Path -LiteralPath $dstParent)) {
                New-Item -ItemType Directory -Path $dstParent -Force | Out-Null
            }
            Copy-Item -LiteralPath $_.FullName -Destination $dstFile -Force
        }

        $destFull = [IO.Path]::GetFullPath($dest) + [IO.Path]::DirectorySeparatorChar
        foreach ($rel in $oldInv) {
            if ($newRelSet.Contains($rel)) { continue }
            if ($rel -eq 'licenses/package-files.txt' -or $rel -eq 'licenses/.deps.sha256') { continue }
            if ($rel.StartsWith('.deps/') -or $rel.StartsWith('runtime/')) { continue }
            if ($rel.Contains('..') -or $rel.Contains('\') -or $rel.Contains(':')) { continue }
            $staleFile = [IO.Path]::GetFullPath((Join-Path $dest ($rel -replace '/', '\')))
            if (-not $staleFile.StartsWith($destFull, [StringComparison]::OrdinalIgnoreCase)) { continue }
            if (Test-Path -LiteralPath $staleFile -PathType Leaf) {
                Remove-Item -LiteralPath $staleFile -Force
            }
        }

        $prefsPath = Join-Path $dest 'preferences.ini'
        if (-not (Test-Path -LiteralPath $prefsPath)) {
            Copy-Item -LiteralPath (Join-Path $dest 'defaults.ini') -Destination $prefsPath -Force
        }

        Write-Host '[5/6] Installing Python packages via pip...'
        & $python -m pip --version >$null 2>$null
        if ($LASTEXITCODE -ne 0) {
            & $python -m ensurepip --upgrade
            if ($LASTEXITCODE -ne 0) {
                throw 'pip is missing and ensurepip failed.'
            }
        }
        $lockFile = Join-Path $dest 'licenses\windows.lock'
        $useLock = Test-Path -LiteralPath $lockFile
        if (-not $useLock) {
            $lockFile = Join-Path $dest 'requirements.txt'
        }
        $depsDir = Join-Path $dest '.deps'
        $markerPath = Join-Path $dest 'licenses\.deps.sha256'
        $lockHash = (Get-FileHash -LiteralPath $lockFile -Algorithm SHA256).Hash.ToLowerInvariant()
        $currentMarker = if (Test-Path -LiteralPath $markerPath) { (Get-Content -LiteralPath $markerPath -Raw).Trim().ToLowerInvariant() } else { '' }
        $needDeps = (
            ($currentMarker -ne $lockHash) -or
            -not (Test-Path -LiteralPath (Join-Path $depsDir 'PySide6\QtWidgets.pyd')) -or
            -not (Test-Path -LiteralPath (Join-Path $depsDir 'winrt\_winrt.cp314-win_amd64.pyd'))
        )
        if ($needDeps) {
            if (Test-Path -LiteralPath $depsDir) {
                Remove-Item -LiteralPath $depsDir -Recurse -Force
            }
            New-Item -ItemType Directory -Path $depsDir -Force | Out-Null
            if ($useLock) {
                & $python -m pip install --only-binary=:all: --require-hashes --no-deps --no-compile --disable-pip-version-check --no-input --target $depsDir -r $lockFile
            } else {
                & $python -m pip install --only-binary=:all: --no-compile --disable-pip-version-check --no-input --target $depsDir -r $lockFile
            }
            if ($LASTEXITCODE -ne 0) {
                throw "pip failed to install dependencies (exit code $LASTEXITCODE)."
            }
            [IO.File]::WriteAllText($markerPath, $lockHash, [Text.UTF8Encoding]::new($false))
        } else {
            Write-Host 'Dependencies are already up to date.'
        }

        $trimScript = Join-Path $tempDir 'trim_clean.py'
        @'
import os, pathlib, sys
dest = pathlib.Path(os.environ["KENAMIC_DEST"])
sys.path.insert(0, str(dest))
import update_core
update_core.trim_native_deps(dest / ".deps")
update_core._clean_artifacts(dest)
'@ | Set-Content -LiteralPath $trimScript -Encoding Ascii
        $prevDestTrim = $env:KENAMIC_DEST
        try {
            $env:KENAMIC_DEST = $dest
            & $python -B $trimScript
            if ($LASTEXITCODE -ne 0) {
                throw 'Failed to trim unused dependencies and clean stale artifacts.'
            }
        } finally {
            $env:KENAMIC_DEST = $prevDestTrim
        }

        $inventoryPath = Join-Path $dest 'licenses\package-files.txt'
        $allowedTopInv = @('Kenamic.ico', 'README.md', 'requirements.txt', 'defaults.ini', 'Huong-dan-su-dung.txt')
        $invFiles = New-Object System.Collections.Generic.List[string]
        Get-ChildItem -LiteralPath $dest -File | ForEach-Object {
            if ($_.Name.EndsWith('.py') -or ($allowedTopInv -contains $_.Name)) {
                $invFiles.Add($_.Name)
            }
        }
        foreach ($sub in @('.deps', 'extension', 'licenses')) {
            $subDir = Join-Path $dest $sub
            if (Test-Path -LiteralPath $subDir) {
                Get-ChildItem -LiteralPath $subDir -Recurse -File | ForEach-Object {
                    $rel = $_.FullName.Substring($dest.Length + 1) -replace '\\', '/'
                    if ($rel -ne 'licenses/package-files.txt') {
                        $invFiles.Add($rel)
                    }
                }
            }
        }
        $invFiles.Add('licenses/package-files.txt')
        $invSorted = $invFiles | Sort-Object -Unique
        [IO.File]::WriteAllText($inventoryPath, (($invSorted -join "`n") + "`n"), [Text.UTF8Encoding]::new($false))

        Write-Host '[6/6] Creating shortcuts, configuring Windows logon and launching...'
        # Use uninstall.make_shortcut (IShellLinkW/IPersistFile) so Unicode shortcut filenames work on all locales.
        $lnkScript = Join-Path $tempDir 'make_links.py'
        @'
import os, pathlib, sys
dest = pathlib.Path(os.environ["KENAMIC_DEST"])
sys.path[:0] = [str(dest), str(dest / ".deps")]
import uninstall
uninstall.make_shortcut(dest, dest / "Kenamic.lnk", "island.py")
uninstall.make_shortcut(dest, dest / uninstall.REMOVE_LINK, "uninstall.py")
'@ | Set-Content -LiteralPath $lnkScript -Encoding Ascii
        $prevDest = $env:KENAMIC_DEST
        try {
            $env:KENAMIC_DEST = $dest
            & $python -B $lnkScript
            if ($LASTEXITCODE -ne 0) {
                throw 'Failed to create Unicode shortcuts.'
            }
        } finally {
            $env:KENAMIC_DEST = $prevDest
        }

        $mainLnk = Join-Path $dest 'Kenamic.lnk'
        $folders = @($programsDir, $desktopDir)
        $autorun = Join-Path $dest 'autorun.py'
        if ($env:KENAMIC_TEST_ROOT -or -not (Test-Path -LiteralPath $autorun)) {
            # Isolated test directories and older releases use local shortcuts only.
            if ($fresh) { $folders += $startupDir }
        } else {
            $mode = if ($fresh) { '--fresh' } else { '--reinstall' }
            & $python -B $autorun $mode
            if ($LASTEXITCODE) { Write-Warning 'Could not configure Kenamic in Task Scheduler.' }
        }
        foreach ($folder in $folders) {
            if (-not (Test-Path -LiteralPath $folder)) {
                New-Item -ItemType Directory -Path $folder -Force | Out-Null
            }
            Copy-Item -LiteralPath $mainLnk -Destination (Join-Path $folder 'Kenamic.lnk') -Force
        }

        $removeName = "G$([char]0x1EE1) c$([char]0x00E0)i $([char]0x0111)$([char]0x1EB7)t Kenamic.lnk"
        $removeLnk = Join-Path $dest $removeName
        Copy-Item -LiteralPath $removeLnk -Destination (Join-Path $programsDir $removeName) -Force

        $launchArgs = '-B "' + (Join-Path $dest 'island.py') + '"'
        $proc = Start-Process -FilePath $pythonw -ArgumentList $launchArgs -WorkingDirectory $dest -PassThru
        Start-Sleep -Seconds 2
        if ($proc.HasExited) {
            throw "Kenamic exited immediately (exit code $($proc.ExitCode)). Check $dest\Kenamic.log."
        }

        Write-Host ''
        Write-Host ("DONE! Kenamic " + $release.tag_name + " is installed and running (PID " + $proc.Id + ").") -ForegroundColor Green
        Write-Host ("Folder:    " + $dest)
        Write-Host ("Extension: " + (Join-Path $dest 'extension'))
        Write-Host 'Shortcuts created on Desktop and Start Menu. Manage automatic launch in the Kenamic menu.'
    } finally {
        if (Test-Path -LiteralPath $tempDir) {
            Remove-Item -LiteralPath $tempDir -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
}
