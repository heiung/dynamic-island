"""Remove only files installed by the ZIP, leaving personal data in place."""
from pathlib import Path
import ctypes
import hashlib
import shutil
import os
import subprocess
import sys

import comtypes.client as cc
from comtypes.shelllink import ShellLink, IShellLinkW
from comtypes.persist import IPersistFile

ROOT = Path(__file__).resolve().parent
TARGET = Path(os.environ["LOCALAPPDATA"]) / "Programs" / "Kenamic"
REMOVE_LINK = "Gỡ cài đặt Kenamic.lnk"
INVENTORY = "licenses/package-files.txt"


def shortcut(path=None):
    link = cc.CreateObject(ShellLink, interface=IShellLinkW)
    if path:
        link.QueryInterface(IPersistFile).Load(str(path), 0)
    return link


def special_folders():
    shell = cc.CreateObject("WScript.Shell", dynamic=True)
    return {k: Path(shell.SpecialFolders.Item(k)) for k in ("Startup", "Desktop", "Programs")}


def pythonw_for(dest):
    bundled = dest/"runtime/pythonw.exe"
    if bundled.is_file():
        return bundled
    py = Path(sys.executable)
    pyw = py.with_name("pythonw.exe")
    return pyw if pyw.is_file() else py


def make_shortcut(dest, path, script="island.py"):
    link = shortcut()
    link.SetPath(str(pythonw_for(dest)))
    link.SetArguments(f'-B "{dest/script}"')
    link.SetWorkingDirectory(str(dest))
    link.SetIconLocation(str(dest/"Kenamic.ico"), 0)
    link.SetDescription(path.stem)
    link.QueryInterface(IPersistFile).Save(str(path), True)


def register(dest, programs):
    # Keep the Windows uninstaller registered by older installer-based copies.
    if any(dest.glob("unins*.exe")):
        return
    path = dest/REMOVE_LINK
    make_shortcut(dest, path, "uninstall.py")
    shutil.copyfile(path, programs/REMOVE_LINK)


def running():
    k = ctypes.windll.kernel32
    k.OpenMutexW.restype = ctypes.c_void_p
    handle = k.OpenMutexW(0x100000, False, "Local\\KenamicIslandPlayer_V1")
    if handle:
        k.CloseHandle(ctypes.c_void_p(handle))
        return True
    return False


def package_files(root):
    if root.resolve() != root or root.is_junction() or root.is_symlink():
        raise ValueError("Thư mục cài đặt đã được chuyển hướng.")
    names = (root/INVENTORY).read_text(encoding="utf8").splitlines()
    required = {"island.py", "wincom.py", INVENTORY}
    if (root/"runtime/pythonw.exe").is_file():
        required.add("runtime/pythonw.exe")
    if not required.issubset(names):
        raise ValueError("Thiếu danh sách tệp cài đặt.")
    for name in names:
        parts = name.split("/")
        if (any(not p or p in (".", "..") or os.path.isreserved(p) or "\\" in p for p in parts)
                or (len(parts) > 1 and parts[0] not in {"runtime", ".deps", "extension", "licenses"})
                or (len(parts) == 1 and not (name.endswith(".py") or name in {
                    "Kenamic.ico", "README.md", "requirements.txt", "defaults.ini", "Huong-dan-su-dung.txt"}))):
            raise ValueError("Đường dẫn không hợp lệ trong danh sách cài đặt.")
        file = root/name
        if file.resolve() != file or file.is_symlink() or file.is_junction() or file.is_dir():
            raise ValueError("Tệp cài đặt đã được chuyển hướng.")
    return names


def owned_links(root, folders):
    bundled = root/"runtime/pythonw.exe"
    has_bundled = bundled.is_file()
    for folder in {*folders.values(), root}:
        for name in ("Kenamic.lnk", REMOVE_LINK):
            path = folder/name
            if path.is_file() and not path.is_symlink():
                link = shortcut(path)
                target = Path(link.GetPath(0))
                target_ok = (target == bundled) if has_bundled else (target.name.casefold() == "pythonw.exe")
                script = "island.py" if name == "Kenamic.lnk" else "uninstall.py"
                if (target_ok
                        and link.GetArguments().casefold() == f'-B "{root/script}"'.casefold()):
                    yield path


# Windows holds the running interpreter and DLLs open. A separate process
# waits for it to exit. Paths are data, never interpolated into commands.
CLEANUP = r"""
$ErrorActionPreference = 'Stop'
try {
$root = Get-Item -LiteralPath (Join-Path $env:LOCALAPPDATA 'Programs\Kenamic')
$inventory = Join-Path $root.FullName 'licenses\package-files.txt'
$parentProcess = Get-Process -Id $env:KENAMIC_PARENT -ErrorAction SilentlyContinue
if ($parentProcess -and !$parentProcess.WaitForExit(15000)) { throw 'Kenamic is still running' }
$bytes = [IO.File]::ReadAllBytes($inventory)
$hash = [BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash($bytes)).Replace('-', '')
if ($hash -ne $env:KENAMIC_INVENTORY) { throw 'File list changed' }
$dirs = @{}
foreach ($relative in ([Text.Encoding]::UTF8.GetString($bytes) -split '\r?\n')) {
    if (!$relative) { continue }
    $file = [IO.Path]::GetFullPath((Join-Path $root.FullName $relative))
    if (!$file.StartsWith($root.FullName + '\', [StringComparison]::OrdinalIgnoreCase)) { throw 'Invalid path' }
    $dir = [IO.Path]::GetDirectoryName($file)
    while ($dir -ne $root.FullName) {
        if (!$dir -or ($dir -eq [IO.Path]::GetDirectoryName($dir))) { throw 'Invalid folder' }
        $dirs[$dir] = $true
        $dir = [IO.Path]::GetDirectoryName($dir)
    }
    if ([IO.File]::Exists($file)) { [IO.File]::Delete($file) }
}
foreach ($dir in ($dirs.Keys | Sort-Object Length -Descending)) {
    if ([IO.Directory]::Exists($dir) -and ![IO.Directory]::GetFileSystemEntries($dir).Length) {
        [IO.Directory]::Delete($dir)
    }
}
if ($env:KENAMIC_NOTIFY) {
    Add-Type -AssemblyName System.Windows.Forms
    [void][Windows.Forms.MessageBox]::Show('Đã gỡ Kenamic. Dữ liệu cá nhân vẫn còn trong ' + $root.FullName, 'Kenamic')
}
} catch {
    if ($env:KENAMIC_NOTIFY) {
        Add-Type -AssemblyName System.Windows.Forms
        [void][Windows.Forms.MessageBox]::Show('Chưa gỡ xong. Hãy cài lại từ ZIP và thử lại. ' + $_, 'Kenamic')
    }
    throw
}
"""


def cleanup_command():
    return [str(Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"),
            "-NoProfile", "-NonInteractive", "-Command", CLEANUP]


def main():
    msg = ctypes.windll.user32.MessageBoxW
    title = "Gỡ cài đặt Kenamic"
    if ROOT != TARGET or not (ROOT/"Kenamic.lnk").is_file():
        raise ValueError("Hãy mở lối tắt gỡ cài đặt trong thư mục Kenamic đã cài.")
    if sys.argv[1:] == ["--register"]:
        register(ROOT, special_folders()["Programs"])
        return
    if running():
        msg(None, "Bấm chuột phải vào Island, chọn Thoát Kenamic rồi thử lại.", title, 64)
        return
    if msg(None, "Gỡ ứng dụng và các lối tắt Kenamic?\n\nCài đặt, khóa cá nhân và lời bài hát sẽ được giữ lại. "
           "Nếu đã thêm tiện ích trình duyệt, hãy gỡ riêng trong trình duyệt.", title, 4 | 32 | 256) != 6:
        return
    digest = hashlib.sha256((ROOT/INVENTORY).read_bytes()).hexdigest()
    package_files(ROOT)
    links = list(owned_links(ROOT, special_folders()))
    subprocess.Popen(cleanup_command(), cwd=ROOT.parent, env=dict(
        os.environ, KENAMIC_PARENT=str(os.getpid()), KENAMIC_INVENTORY=digest, KENAMIC_NOTIFY="1"),
                     creationflags=subprocess.CREATE_NO_WINDOW)
    for path in links:
        path.unlink()


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        ctypes.windll.user32.MessageBoxW(None, str(error), "Chưa gỡ được Kenamic", 16)
        sys.exit(1)
