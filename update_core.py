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

VERSION = "1.4.3"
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


def installed():
    return ROOT.resolve() in install_locations() and (ROOT/"runtime/pythonw.exe").is_file() and os.access(ROOT, os.W_OK)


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
        # A separate copy keeps the installed DLLs unlocked during replacement.
        shutil.copytree(ROOT/"runtime", job/"runtime", ignore=shutil.ignore_patterns("__pycache__"))
        proc = subprocess.Popen([job/"runtime/pythonw.exe", "-B", ROOT/"update_core.py",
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


def unpack(body, dest):
    import io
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
                if not (name.endswith(".py") or name in {"README.md", "requirements.txt", "Huong-dan-su-dung.txt",
                                                        "defaults.ini", "Kenamic.ico"}):
                    continue
                if name in ("installer.py", "verify.py"):
                    continue
            elif parts[0] not in {"runtime", "extension", "licenses", ".deps"}:
                continue
            path = dest / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as out, archive.open(member) as src:
                shutil.copyfileobj(src, out)
    for file in ("island.py", "update_core.py", "updater.py", "runtime/pythonw.exe", "extension/manifest.json"):
        if not (dest/file).is_file():
            raise ValueError("Missing package component")


def replace_files(root, job, start):
    """Only replace program files. Restore previous bytes on failure, including failed boots."""
    import filecmp
    changes = []
    incoming = job/"incoming"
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
        start()
    except Exception:
        for path, backup in reversed(changes):
            if backup:
                backup.replace(path)
            else:
                path.unlink(missing_ok=True)
        raise


def job_path(name):
    if not re.fullmatch(r"\.update-[a-z0-9_]{8}", name):
        raise ValueError("Invalid update folder")
    path = ROOT/name
    if path.resolve() != path:
        raise ValueError("Redirected update folder")
    return path


def launch(job, expected):
    proc = subprocess.Popen([ROOT/"runtime/pythonw.exe", "-B", ROOT/"island.py",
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
    unpack(body, job/"incoming")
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
        replace_files(ROOT, job, lambda: launch(job, data["version"]))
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
