"""Signed Kenamic updates. The helper uses only the standard library and Windows CNG."""
import base64
import ctypes
from ctypes import c_void_p, byref
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import winreg
import zipfile

VERSION = "1.4.10"
APP_UNINSTALL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\{40B932F2-264F-4A30-8861-7663CE7F8D3D}_is1"
ROOT = Path(__file__).resolve().parent
TARGET = Path(os.environ["LOCALAPPDATA"]) / "Programs" / "Kenamic"
RELEASES = "https://github.com/heiung/dynamic-island/releases"
ARCHIVE = "Kenamic-Windows11-x64.zip"
PUBLIC = "RUNTMSAAAABEARTlxeoHC3IqysVmcfRDFioO1iK70xlk356pjZRsVd3TJxm+5ZyYnCe7Y7EddTJhxrGFOZi7Ju8vvODElzZH"


def version(value):
    if not re.fullmatch(r"(?:0|[1-9]\d{0,4})(?:\.(?:0|[1-9]\d{0,4})){2}", value, re.ASCII):
        raise ValueError("Invalid version")
    return tuple(map(int, value.split(".")))


def verify(payload, signature):
    # Raw P-256 signature (IEEE P1363) over SHA-256, using the pinned public key.
    cng = ctypes.WinDLL("bcrypt")
    alg, key = c_void_p(), c_void_p()
    blob = base64.b64decode(PUBLIC, validate=True)
    digest = hashlib.sha256(payload).digest()
    try:
        if (len(signature) != 64 or
            cng.BCryptOpenAlgorithmProvider(byref(alg), "ECDSA_P256", None, 0) or
            cng.BCryptImportKeyPair(alg, None, "ECCPUBLICBLOB", byref(key), blob, len(blob), 0) or
            cng.BCryptVerifySignature(key, None, digest, len(digest), signature, len(signature), 0)):
            raise ValueError("Invalid release signature")
    finally:
        if key:
            cng.BCryptDestroyKey(key)
        if alg:
            cng.BCryptCloseAlgorithmProvider(alg, 0)


def manifest(raw):
    envelope = json.loads(raw)
    payload, signature = (base64.b64decode(envelope[k], validate=True) for k in ("payload", "signature"))
    verify(payload, signature)
    data = json.loads(payload)
    version(data["version"])
    if (data["app"] != "heiung/dynamic-island" or
        not re.fullmatch("[a-f0-9]{64}", data["sha256"]) or
        type(data["size"]) is not int or not 0 < data["size"] <= 150*1024**2 or
        not isinstance(data["notes"], str)):
        raise ValueError("Invalid release metadata")
    return data


def fetch(url, timeout=18):
    from windows_http import get
    return get(url, "Kenamic/"+VERSION, timeout)


def _read_latest():
    url = RELEASES + "/latest/download/update.json?t=" + str(int(time.time()))
    with fetch(url) as response:
        raw = response.read(65537)
    if len(raw) > 65536:
        raise ValueError("Oversized update metadata")
    return raw


def latest():
    raw = _read_latest()
    return manifest(raw), raw


def background_latest():
    """Release the system HTTPS and proxy working set after infrequent background checks."""
    python = ROOT/"runtime/python.exe"
    if not python.is_file() or not sys.flags.isolated:
        return latest()
    # Keep the UI process independent of the download. Only accept signed data,
    # exactly as for manual checks. No temporary files or shell are required.
    try:
        result = subprocess.run([python, "-B", ROOT/"update_core.py", "--latest"],
                                cwd=ROOT, stdout=subprocess.PIPE, timeout=60,
                                creationflags=subprocess.CREATE_NO_WINDOW)
    except (OSError, subprocess.TimeoutExpired):
        return latest()
    if result.returncode == 2:
        raise ConnectionError("Update server unavailable")
    if result.returncode or len(result.stdout) > 65536:
        raise ValueError("Invalid update metadata")
    return manifest(result.stdout), result.stdout


def receive(stream, data, progress):
    output = bytearray()
    while block := stream.read(128*1024):
        output.extend(block)
        if len(output) > data["size"]:
            raise ValueError("Oversized package")
        progress(int(100*len(output)/data["size"]))
    validate(output, data)
    return output


def validate(body, data):
    if len(body) != data["size"] or hashlib.sha256(body).hexdigest() != data["sha256"]:
        raise ValueError("Corrupt package")


def install_locations():
    locations = {TARGET.resolve()}
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, APP_UNINSTALL_KEY) as key:
            loc, _ = winreg.QueryValueEx(key, "InstallLocation")
            if loc:
                locations.add(Path(str(loc).strip()).resolve())
    except OSError:
        pass
    return locations


def bundled_runtime(root=None):
    base = ROOT if root is None else Path(root)
    return (base/"runtime/pythonw.exe").is_file()


def host_python(windowed=False):
    exe = Path(sys.executable)
    target = exe.with_name("pythonw.exe" if windowed else "python.exe")
    return target if target.is_file() else exe


def pythonw(root=None):
    base = ROOT if root is None else Path(root)
    if bundled_runtime(base):
        return base/"runtime/pythonw.exe"
    return host_python(windowed=True)


def native_installed(root=None):
    base = ROOT if root is None else Path(root)
    return (not bundled_runtime(base)
            and (base/".deps/PySide6/QtWidgets.pyd").is_file()
            and (base/"licenses/package-files.txt").is_file()
            and host_python(windowed=True).is_file())


def installed():
    return (ROOT.resolve() in install_locations()
            and (bundled_runtime() or native_installed())
            and os.access(ROOT, os.W_OK))


def prepare(raw, progress):
    data = manifest(raw)
    if not installed() or version(data["version"]) <= version(VERSION):
        raise ValueError("Not an upgrade")
    url = RELEASES + "/download/v" + data["version"] + "/" + ARCHIVE
    with fetch(url) as stream:
        body = receive(stream, data, progress)
    job = Path(tempfile.mkdtemp(dir=ROOT, prefix=".update-"))
    try:
        (job/"update.json").write_bytes(raw)
        (job/ARCHIVE).write_bytes(body)
        if bundled_runtime():
            # A separate copy keeps the installed DLLs unlocked during replacement.
            shutil.copytree(ROOT/"runtime", job/"runtime", ignore=shutil.ignore_patterns("__pycache__"))
            runner = job/"runtime/pythonw.exe"
        else:
            runner = host_python(windowed=True)
        proc = subprocess.Popen([runner, "-B", ROOT/"update_core.py",
                                 str(os.getpid()), job.name], cwd=job)
        for _ in range(200):
            if proc.poll() is not None:
                raise OSError("Updater could not start")
            if (job/"ready").is_file():
                return
            time.sleep(.1)
        proc.terminate()
        proc.wait(timeout=5)
        raise OSError("Updater did not start in time")
    except Exception:
        shutil.rmtree(job, ignore_errors=True)
        raise


def unpack(body, dest, native=False):
    import io
    allowed_top = {"README.md", "requirements.txt", "Huong-dan-su-dung.txt",
                   "defaults.ini", "Kenamic.ico"}
    with zipfile.ZipFile(io.BytesIO(body)) as archive:
        if sum(f.file_size for f in archive.infolist()) > 512*1024**2:
            raise ValueError("Oversized archive")
        for member in archive.infolist():
            if not member.filename.startswith("Kenamic/") or member.is_dir():
                continue
            name = member.filename.removeprefix("Kenamic/")
            parts = name.split("/")
            if any(p in ("", ".", "..") or p.endswith((".", " ")) or os.path.isreserved(p) or
                   "\\" in p or ":" in p for p in parts):
                raise ValueError("Invalid archive path")
            if len(parts) == 1:
                if not (name.endswith(".py") or name in allowed_top):
                    continue
                if name in ("installer.py", "verify.py"):
                    continue
            elif native:
                if parts[0] not in {"extension", "licenses"}:
                    continue
                if name == "licenses/package-files.txt":
                    continue
            elif parts[0] not in {"runtime", "extension", "licenses", ".deps"}:
                continue
            if native and name.lower().endswith((".exe", ".dll", ".pyd")):
                continue
            path = dest / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as out, archive.open(member) as src:
                shutil.copyfileobj(src, out)
    required = ("island.py", "update_core.py", "updater.py", "extension/manifest.json")
    if not native:
        required += ("runtime/pythonw.exe",)
    for file in required:
        if not (dest/file).is_file():
            raise ValueError("Missing package component")


def write_native_inventory(root):
    allowed_top = {"Kenamic.ico", "README.md", "requirements.txt", "defaults.ini", "Huong-dan-su-dung.txt"}
    items = set()
    for p in root.iterdir():
        if p.is_file() and p.name not in ("installer.py", "verify.py") and (p.name.endswith(".py") or p.name in allowed_top):
            items.add(p.name)
    for sub in (".deps", "extension", "licenses"):
        sub_dir = root/sub
        if sub_dir.is_dir():
            for p in sub_dir.rglob("*"):
                if p.is_file():
                    rel = p.relative_to(root).as_posix()
                    if rel != "licenses/package-files.txt":
                        items.add(rel)
    items.add("licenses/package-files.txt")
    inv = root/"licenses/package-files.txt"
    inv.parent.mkdir(parents=True, exist_ok=True)
    inv.write_text("\n".join(sorted(items))+"\n", encoding="utf-8", newline="\n")


def _safe_inventory(root):
    inv = root/"licenses/package-files.txt"
    if not inv.is_file():
        return set()
    allowed_top = {"Kenamic.ico", "README.md", "requirements.txt", "defaults.ini", "Huong-dan-su-dung.txt"}
    try:
        lines = inv.read_text(encoding="utf-8").splitlines()
    except OSError:
        return set()
    out = set()
    for name in lines:
        if not name:
            continue
        parts = name.split("/")
        if (any(not p or p in (".", "..") or os.path.isreserved(p) or "\\" in p or ":" in p for p in parts)
                or (len(parts) > 1 and parts[0] not in {"runtime", ".deps", "extension", "licenses"})
                or (len(parts) == 1 and not (name.endswith(".py") or name in allowed_top))):
            continue
        out.add(name)
    return out


def trim_native_deps(deps_dir):
    """Trim unused Qt/dev files from a pip-installed .deps folder without modifying kept binaries."""
    deps = Path(deps_dir)
    if not deps.is_dir():
        return
    keep_top_dirs = {"comtypes", "PySide6", "shiboken6", "winrt"}
    keep_pyside_top = {
        "__init__.py", "_config.py", "_git_pyside_version.py", "pyside6.abi3.dll",
        "Qt6Core.dll", "Qt6Widgets.dll", "Qt6Gui.dll",
        "QtCore.pyd", "QtGui.pyd", "QtWidgets.pyd",
    }
    keep_plugins = {"qwindows.dll", "qmodernwindowsstyle.dll", "qico.dll", "qjpeg.dll", "qgif.dll", "qwebp.dll"}
    for entry in list(deps.iterdir()):
        name = entry.name
        if entry.is_dir():
            if name.endswith(".dist-info") or name in keep_top_dirs:
                continue
            shutil.rmtree(entry, ignore_errors=True)
        elif name != "typing_extensions.py":
            entry.unlink(missing_ok=True)
    pyside = deps/"PySide6"
    if pyside.is_dir():
        for p in list(pyside.rglob("*")):
            if not p.is_file():
                continue
            rel = p.relative_to(pyside)
            if len(rel.parts) == 1:
                if rel.name not in keep_pyside_top:
                    p.unlink(missing_ok=True)
            elif rel.parts[0] == "plugins" and rel.name in keep_plugins:
                continue
            else:
                p.unlink(missing_ok=True)
    shiboken = deps/"shiboken6"
    if shiboken.is_dir():
        for entry in list(shiboken.iterdir()):
            if entry.is_dir():
                shutil.rmtree(entry, ignore_errors=True)
    comtypes = deps/"comtypes"
    if comtypes.is_dir():
        for p in list(comtypes.rglob("*")):
            if not p.is_file():
                continue
            rel = p.relative_to(comtypes)
            if (any(part in ("test", "tests", "__pycache__") for part in rel.parts)
                    or (rel.parts[0] == "gen" and rel.name != "__init__.py")):
                p.unlink(missing_ok=True)
    winrt = deps/"winrt"
    if winrt.is_dir():
        for p in list(winrt.rglob("*")):
            if not p.is_file():
                continue
            if any(part in ("test", "tests", "__pycache__") for part in p.relative_to(winrt).parts):
                p.unlink(missing_ok=True)
    _prune_empty(deps, (".",))


def _prune_empty(root, subdirs=("runtime", ".deps", "extension", "licenses")):
    base = Path(root)
    for sub in subdirs:
        target = base if sub == "." else base/sub
        if not target.is_dir():
            continue
        for dirpath, _, _ in os.walk(target, topdown=False):
            dp = Path(dirpath)
            if dp == base:
                continue
            try:
                if not any(dp.iterdir()):
                    dp.rmdir()
            except OSError:
                pass


def _clean_artifacts(root, keep_job=None):
    base = Path(root)
    for cache_dir in list(base.rglob("__pycache__")):
        if cache_dir.is_dir():
            shutil.rmtree(cache_dir, ignore_errors=True)
    for entry in list(base.iterdir()):
        if entry.is_dir() and entry.name.startswith(".update-") and entry.name != keep_job:
            shutil.rmtree(entry, ignore_errors=True)
    lyrics_dir = base/"lyrics"
    if lyrics_dir.is_dir():
        try:
            if not any(lyrics_dir.iterdir()):
                lyrics_dir.rmdir()
        except OSError:
            pass
    _prune_empty(base)


def sync_native_deps(root, incoming, job):
    lock = incoming/"licenses/windows.lock"
    use_lock = lock.is_file()
    if not use_lock:
        lock = incoming/"requirements.txt"
    if not lock.is_file():
        return (None, None)
    lock_hash = hashlib.sha256(lock.read_bytes()).hexdigest()
    marker = root/"licenses/.deps.sha256"
    current = marker.read_text(encoding="utf-8").strip().lower() if marker.is_file() else ""
    deps_ok = (current == lock_hash
               and (root/".deps/PySide6/QtWidgets.pyd").is_file()
               and (root/".deps/winrt/_winrt.cp314-win_amd64.pyd").is_file())
    if deps_ok:
        return (None, None)
    new_deps = job/"new_deps"
    shutil.rmtree(new_deps, ignore_errors=True)
    new_deps.mkdir(parents=True, exist_ok=True)
    cmd = [str(host_python(windowed=False)), "-m", "pip", "install", "--only-binary=:all:"]
    if use_lock:
        cmd += ["--require-hashes", "--no-deps"]
    cmd += ["--no-compile", "--disable-pip-version-check", "--no-input",
            "--target", str(new_deps), "-r", str(lock)]
    result = subprocess.run(cmd, cwd=job, creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:
        shutil.rmtree(new_deps, ignore_errors=True)
        raise OSError(f"pip failed to update dependencies (exit code {result.returncode})")
    trim_native_deps(new_deps)
    return (new_deps, lock_hash)


def replace_files(root, job, start, native=False, new_deps=None, lock_hash=None):
    """Replace program files and prune obsolete ones. Restore previous bytes on failure."""
    import filecmp
    changes = []
    deps_swapped = False
    incoming = job/"incoming"
    deps_dir = root/".deps"
    prev_deps = job/"prev_deps"
    old_inv = _safe_inventory(root)
    new_rels = {p.relative_to(incoming).as_posix() for p in incoming.rglob("*") if p.is_file()}
    try:
        for source in incoming.rglob("*"):
            if not source.is_file():
                continue
            rel = source.relative_to(incoming)
            path = root/rel
            if path.resolve() != path or path.is_symlink():
                raise OSError("Redirected destination")
            if path.exists() and filecmp.cmp(path, source, shallow=False):
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            backup = None
            if path.exists():
                backup = job/"previous"/rel
                backup.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, backup)
            source.replace(path)
            changes.append((path, backup))
        obsolete = old_inv - new_rels
        for rel in sorted(obsolete):
            if rel in ("licenses/package-files.txt", "licenses/.deps.sha256"):
                continue
            if native and (rel.startswith(".deps/") or rel.startswith("runtime/")):
                continue
            path = root/rel
            if not path.is_file() or path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
                continue
            backup = job/"previous"/rel
            backup.parent.mkdir(parents=True, exist_ok=True)
            path.replace(backup)
            changes.append((path, backup))
        if native:
            if new_deps is not None:
                if deps_dir.exists():
                    shutil.rmtree(prev_deps, ignore_errors=True)
                    deps_dir.replace(prev_deps)
                new_deps.replace(deps_dir)
                deps_swapped = True
                if lock_hash:
                    marker = root/"licenses/.deps.sha256"
                    marker.parent.mkdir(parents=True, exist_ok=True)
                    backup = None
                    if marker.exists():
                        backup = job/"previous/licenses/.deps.sha256"
                        backup.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(marker, backup)
                    marker.write_text(lock_hash, encoding="utf-8")
                    changes.append((marker, backup))
            inv = root/"licenses/package-files.txt"
            inv_backup = None
            if inv.exists():
                inv_backup = job/"previous/licenses/package-files.txt"
                inv_backup.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(inv, inv_backup)
            write_native_inventory(root)
            changes.append((inv, inv_backup))
        start()
    except Exception:
        if deps_swapped:
            shutil.rmtree(deps_dir, ignore_errors=True)
            if prev_deps.exists():
                prev_deps.replace(deps_dir)
        for path, backup in reversed(changes):
            if backup:
                path.parent.mkdir(parents=True, exist_ok=True)
                backup.replace(path)
            else:
                path.unlink(missing_ok=True)
        raise
    _clean_artifacts(root, keep_job=job.name)


def job_path(name):
    if not re.fullmatch(r"\.update-[a-z0-9_]{8}", name):
        raise ValueError("Invalid update folder")
    path = ROOT/name
    if path.resolve() != path:
        raise ValueError("Redirected update folder")
    return path


def launch(job, expected):
    proc = subprocess.Popen([pythonw(), "-B", ROOT/"island.py",
                             "--update-result", job.name, expected], cwd=ROOT)
    if expected == "rollback":
        return
    for _ in range(300):
        if proc.poll() is not None:
            raise OSError("Startup failed")
        if (job/"started").is_file():
            return
        time.sleep(.1)
    proc.terminate()
    proc.wait(timeout=10)
    raise OSError("Startup timeout")


def helper(pid, name):
    if not installed():
        raise ValueError("Invalid install directory")
    job = job_path(name)
    data = manifest((job/"update.json").read_bytes())
    if version(data["version"]) <= version(VERSION):
        raise ValueError("Not a newer release")
    body = (job/ARCHIVE).read_bytes()
    validate(body, data)
    native = not bundled_runtime()
    unpack(body, job/"incoming", native=native)
    kernel = ctypes.WinDLL("kernel32")
    kernel.OpenProcess.restype = c_void_p
    parent = c_void_p(kernel.OpenProcess(0x100000, False, pid))
    if not parent:
        raise OSError("Parent unavailable")
    try:
        (job/"ready").touch()
        if kernel.WaitForSingleObject(parent, 30000) != 0:
            return
    finally:
        kernel.CloseHandle(parent)
    try:
        new_deps, lock_hash = sync_native_deps(ROOT, job/"incoming", job) if native else (None, None)
        if native and new_deps is None and (
                (ROOT/".deps/PySide6/opengl32sw.dll").exists() or (ROOT/".deps/bin").exists()):
            trim_native_deps(ROOT/".deps")
        replace_files(ROOT, job, lambda: launch(job, data["version"]),
                      native=native, new_deps=new_deps, lock_hash=lock_hash)
    except Exception:
        launch(job, "rollback")


if __name__ == "__main__":
    if sys.argv[1:] == ["--latest"]:
        try:
            sys.stdout.buffer.write(_read_latest())
        except OSError:
            sys.exit(2)
    else:
        helper(int(sys.argv[1]), sys.argv[2])
