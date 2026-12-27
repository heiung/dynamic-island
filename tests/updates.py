"""Exercise the update panel, signature, file replacement and rollback in isolation."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import zipfile
from unittest.mock import patch

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
import update_core as core
from island import Island, QApplication, QSettings, Qt
from hub import Panel
from PySide6.QtTest import QTest


def reject(fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError("Invalid input accepted")


def test_files(td):
    assert core.version("1.10.0") > core.version("1.9.0")
    for bad in ("1.0", "2.0.0/../", "-1.0.0", "01.2.3"):
        reject(lambda: core.version(bad))
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("Kenamic/../outside", "stop")
    reject(lambda: core.unpack(archive.getvalue(), td/"unsafe"))
    assert not (td/"outside").exists()
    job = td/"job"
    pending = job/"incoming"
    pending.mkdir(parents=True)
    dest = td/"install"
    dest.mkdir()
    (dest/"preferences.ini").write_bytes(b"prefs")
    (dest/"island.py").write_bytes(b"old")
    def stage():
        (pending/"island.py").write_bytes(b"new")
        (pending/"updater.py").write_bytes(b"added")
    stage()
    def fail():
        assert (dest/"island.py").read_bytes() == b"new"
        raise RuntimeError()
    try:
        core.replace_files(dest, job, fail)
    except RuntimeError:
        pass
    assert (dest/"island.py").read_bytes() == b"old" and not (dest/"updater.py").exists()
    stage()
    core.replace_files(dest, job, lambda: None)
    assert (dest/"island.py").read_bytes() == b"new" and (dest/"preferences.ini").read_bytes() == b"prefs"
    custom = td/"custom-install"
    (custom/"runtime").mkdir(parents=True)
    (custom/"runtime/pythonw.exe").write_bytes(b"py")
    with patch.object(core, "ROOT", custom.resolve()), patch.object(core, "install_locations", return_value={custom.resolve()}):
        assert core.installed()
    with patch.object(core, "ROOT", custom.resolve()), patch.object(core, "install_locations", return_value={dest.resolve()}):
        assert not core.installed()
    print("Version, path validation, custom install dir, rollback and upgrade OK")


def test_signed(td):
    raw = (root/"dist/update.json").read_bytes()
    info = core.manifest(raw)
    assert info["version"] == core.VERSION
    bad = json.loads(raw)
    bad["payload"] = base64.b64encode(base64.b64decode(bad["payload"]) + b" ").decode()
    reject(lambda: core.manifest(json.dumps(bad)))
    if "--zip-only" in sys.argv:
        assert "setupSha256" not in info
    else:
        exe = (root/"dist/Kenamic-Setup.exe").read_bytes()
        assert hashlib.sha256(exe).hexdigest() == info["setupSha256"]
        check_authenticode()
    with (root/"dist"/core.ARCHIVE).open("rb") as stream:
        body = core.receive(stream, info, lambda pct: None)
    core.unpack(body, td/"unpacked")
    assert (td/"unpacked/updater.py").read_text(encoding="utf8") == (root/"updater.py").read_text(encoding="utf8")
    assert not (td/"unpacked/preferences.ini").exists()
    legacy_zip = (root/"dist/HeiuNG-Windows11-x64.zip").read_bytes()
    assert hashlib.sha256(legacy_zip).hexdigest() == info["sha256"] and len(legacy_zip) == info["size"]
    with zipfile.ZipFile(io.BytesIO(legacy_zip)) as z:
        names = set(z.namelist())
        for req in ("HeiuNG/island.py", "HeiuNG/update_core.py", "HeiuNG/updater.py",
                    "HeiuNG/air.py", "HeiuNG/licenses/LICENSE",
                    "Kenamic/logo.png", "Kenamic/cover.png", "HeiuNG/logo.png", "HeiuNG/cover.png",
                    "HeiuNG/runtime/pythonw.exe", "HeiuNG/extension/manifest.json", "HeiuNG/HeiuNG.ico"):
            assert req in names, req
        for name in ("island.py", "air.py"):
            assert z.read("HeiuNG/"+name).replace(b"\r\n", b"\n") == (root/name).read_bytes().replace(b"\r\n", b"\n")
        assert not any(n.endswith(("air_secret.py", ".iqair_key")) for n in names)
    body[0] ^= 1
    reject(lambda: core.validate(body, info))
    reject(lambda: core.receive(io.BytesIO(b"partial"), info, lambda pct: None))
    print("Signature, SHA-256, truncation, tampering and full extraction OK")


def check_authenticode():
    import subprocess
    # Windows PowerShell must load its own Security module even under PowerShell 7.
    env = os.environ.copy()
    env.pop("PSMODULEPATH", None)
    sig_check = subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         "$s=Get-AuthenticodeSignature -LiteralPath 'dist/Kenamic-Setup.exe'; "
         "if (!$s.TimeStamperCertificate -or $s.Status -ne 'Valid' -or $s.SignerCertificate.Subject -eq $s.SignerCertificate.Issuer) { exit 1 }; "
         "Write-Output ($s.Status.ToString() + ' ' + $s.SignerCertificate.Subject + ' ' + $s.SignerCertificate.SignatureAlgorithm.FriendlyName)"],
        cwd=root, env=env, stdout=subprocess.PIPE, text=True, check=True)
    print("Setup Authenticode:", sig_check.stdout.strip())


def test_ui(td):
    app = QApplication([])
    bar = Island()
    bar.settings = QSettings(str(td/"preferences.ini"), QSettings.IniFormat)
    bar.theme = 3
    h = bar.hub
    u = h.updates
    panel = h.panel = Panel(h)
    h.data = dict(power=(84,True))
    panel.sync()
    page = panel.update_page
    panel.show()
    def click(button):
        QTest.mouseClick(button, Qt.LeftButton, pos=button.rect().center())
        QTest.qWait(250)
    info = dict(version="9.9.9", notes="• Thêm cảnh phố đêm Hà Nội\n• Cải thiện chuyển động trên Taskbar", size=31000000)
    calls = []
    def fake_latest():
        calls.append(info["version"])
        return (dict(info), b"demo")
    with patch.object(core, "installed", return_value=True), patch.object(core, "latest", side_effect=fake_latest):
        click(panel.tabs[4])
        assert panel.pages.currentIndex() == 4 and u.phase == "available" and len(calls) == 1
        click(panel.tabs[0])
        click(panel.tabs[4])
        assert len(calls) == 2 and u.phase == "available"
        assert page.silent.isEnabled() and not page.silent.isChecked()
        click(page.silent)
        assert bar.settings.value("autoInstall", type=bool)
        click(page.auto)
        assert not page.silent.isEnabled() and not page.silent.isChecked()
        click(page.auto)
        panel.grab().save(str(root/"tests/available.png"))
        with patch.object(u, "work") as work:
            click(page.action)
            assert work.called and u.phase == "downloading"
            u.advance(64)
            panel.grab().save(str(root/"tests/downloading.png"))
            bar.resize(334,38)
            bar.grab().save(str(root/"tests/update-island.png"))
            assert h.event[0] == "update" and not page.action.isEnabled()
        u.finish("failed", "Không thể tải xuống")
        assert page.action.isEnabled()
        info["version"] = core.VERSION
        click(page.action)
        assert u.phase == "current" and len(calls) == 3
        click(panel.tabs[0])
        click(panel.tabs[4])
        assert len(calls) == 4 and u.phase == "current"
        panel.grab().save(str(root/"tests/current.png"))
    print("Update panel, toggles, progress, error and retry OK")


with tempfile.TemporaryDirectory() as tmp:
    # Match the application's canonical ROOT even when TEMP uses an 8.3 alias.
    td = Path(tmp).resolve()
    test_files(td)
    if "--signed" in sys.argv:
        test_signed(td)
    test_ui(td)
