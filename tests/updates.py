"""Exercise the update panel, signature, file replacement and rollback in isolation."""
import base64
import hashlib
import io
import json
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
    # Bundled obsolete-file pruning + rollback.
    (dest/"licenses").mkdir(exist_ok=True)
    (dest/"old_removed.py").write_bytes(b"obsolete")
    (dest/"keep_user.txt").write_bytes(b"mine")
    (dest/"licenses/package-files.txt").write_text("island.py\nold_removed.py\nlicenses/package-files.txt\n", encoding="utf-8")
    pjob = td/"pjob"
    (pjob/"incoming").mkdir(parents=True)
    (pjob/"incoming/island.py").write_bytes(b"new2")
    def fail_prune():
        assert not (dest/"old_removed.py").exists() and (dest/"keep_user.txt").exists()
        raise RuntimeError("fail prune")
    try:
        core.replace_files(dest, pjob, fail_prune, native=False)
    except RuntimeError:
        pass
    assert (dest/"old_removed.py").read_bytes() == b"obsolete" and (dest/"island.py").read_bytes() == b"new"
    (pjob2 := td/"pjob2"/"incoming").mkdir(parents=True)
    (pjob2/"island.py").write_bytes(b"new2")
    core.replace_files(dest, pjob2.parent, lambda: None, native=False)
    assert not (dest/"old_removed.py").exists() and (dest/"keep_user.txt").read_bytes() == b"mine"
    assert (dest/"preferences.ini").read_bytes() == b"prefs"
    # Native Python (setup.ps1) install layout: no runtime/, has .deps + package-files.txt.
    native_root = td/"native-install"
    (native_root/".deps/PySide6").mkdir(parents=True)
    (native_root/".deps/PySide6/QtWidgets.pyd").write_bytes(b"qt")
    (native_root/".deps/winrt").mkdir(parents=True)
    (native_root/".deps/winrt/_winrt.cp314-win_amd64.pyd").write_bytes(b"rt")
    (native_root/"licenses").mkdir(parents=True)
    (native_root/"island.py").write_bytes(b"old-island")
    (native_root/"wincom.py").write_bytes(b"ok")
    (native_root/"preferences.ini").write_bytes(b"prefs")
    (native_root/"licenses/windows.lock").write_bytes(b"lock-v1")
    lock_h1 = hashlib.sha256(b"lock-v1").hexdigest()
    (native_root/"licenses/.deps.sha256").write_text(lock_h1, encoding="utf-8")
    core.write_native_inventory(native_root)
    with patch.object(core, "ROOT", native_root.resolve()), patch.object(core, "install_locations", return_value={native_root.resolve()}):
        assert core.native_installed() and core.installed()
    with patch.object(core, "ROOT", native_root.resolve()), patch.object(core, "install_locations", return_value={dest.resolve()}):
        assert not core.installed()
    # Native unpack strictly excludes runtime/, .deps/, package-files.txt, and binaries.
    nzip = io.BytesIO()
    with zipfile.ZipFile(nzip, "w") as z:
        z.writestr("Kenamic/island.py", b"new-island")
        z.writestr("Kenamic/wincom.py", b"ok")
        z.writestr("Kenamic/update_core.py", b"new-core")
        z.writestr("Kenamic/updater.py", b"new-upd")
        z.writestr("Kenamic/extension/manifest.json", b"{}")
        z.writestr("Kenamic/licenses/windows.lock", b"lock-v1")
        z.writestr("Kenamic/licenses/package-files.txt", b"runtime/pythonw.exe\n")
        z.writestr("Kenamic/runtime/pythonw.exe", b"mz")
        z.writestr("Kenamic/.deps/PySide6/QtWidgets.pyd", b"pyd")
    njob = td/"njob"
    nin = njob/"incoming"
    core.unpack(nzip.getvalue(), nin, native=True)
    assert (nin/"island.py").is_file() and (nin/"extension/manifest.json").is_file()
    assert not (nin/"runtime").exists() and not (nin/".deps").exists()
    assert not (nin/"licenses/package-files.txt").exists()
    # sync_native_deps skips pip when lock hash matches.
    with patch.object(core.subprocess, "run") as run_mock:
        assert core.sync_native_deps(native_root, nin, njob) == (None, None)
        assert not run_mock.called
    # Native replace_files rolls back source files, .deps swap, .deps.sha256, and inventory on failure.
    old_inv = (native_root/"licenses/package-files.txt").read_bytes()
    fake_new_deps = njob/"new_deps"
    (fake_new_deps/"PySide6").mkdir(parents=True)
    (fake_new_deps/"PySide6/QtWidgets.pyd").write_bytes(b"qt-new")
    lock_h2 = hashlib.sha256(b"lock-v2").hexdigest()
    def fail_native():
        assert (native_root/"island.py").read_bytes() == b"new-island"
        assert (native_root/".deps/PySide6/QtWidgets.pyd").read_bytes() == b"qt-new"
        assert (native_root/"licenses/.deps.sha256").read_text(encoding="utf-8") == lock_h2
        raise RuntimeError("boot fail")
    try:
        core.replace_files(native_root, njob, fail_native, native=True, new_deps=fake_new_deps, lock_hash=lock_h2)
    except RuntimeError:
        pass
    assert (native_root/"island.py").read_bytes() == b"old-island"
    assert (native_root/".deps/PySide6/QtWidgets.pyd").read_bytes() == b"qt"
    assert (native_root/"licenses/.deps.sha256").read_text(encoding="utf-8") == lock_h1
    assert (native_root/"licenses/package-files.txt").read_bytes() == old_inv
    # Successful native replace updates source, prunes obsolete lyrics.py (restored on rollback), preserves .deps + prefs.
    (native_root/"lyrics.py").write_bytes(b"legacy")
    (native_root/"keep_note.txt").write_bytes(b"user")
    core.write_native_inventory(native_root)
    njob_obs = td/"njob_obs"
    core.unpack(nzip.getvalue(), njob_obs/"incoming", native=True)
    def fail_obs():
        assert not (native_root/"lyrics.py").exists() and (native_root/"keep_note.txt").exists()
        raise RuntimeError("obs fail")
    try:
        core.replace_files(native_root, njob_obs, fail_obs, native=True)
    except RuntimeError:
        pass
    assert (native_root/"lyrics.py").read_bytes() == b"legacy"
    njob2 = td/"njob2"
    core.unpack(nzip.getvalue(), njob2/"incoming", native=True)
    core.replace_files(native_root, njob2, lambda: None, native=True)
    assert not (native_root/"lyrics.py").exists() and (native_root/"keep_note.txt").read_bytes() == b"user"
    assert (native_root/"island.py").read_bytes() == b"new-island"
    assert (native_root/".deps/PySide6/QtWidgets.pyd").read_bytes() == b"qt"
    assert (native_root/"preferences.ini").read_bytes() == b"prefs"
    # Verify trim_native_deps drops unused Qt/bin files while keeping required runtime binaries.
    trim_dir = td/"trim-deps"
    for rel in ("bin/qt.exe", "PySide6/opengl32sw.dll", "PySide6/Qt6Quick.dll",
                "PySide6/plugins/sqldrivers/qsqlite.dll", "PySide6/Qt6Core.dll",
                "PySide6/QtWidgets.pyd", "PySide6/plugins/platforms/qwindows.dll",
                "shiboken6/msvcp140.dll", "pyside6_essentials-6.12.1.dist-info/METADATA"):
        fp = trim_dir/rel
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_bytes(b"x")
    core.trim_native_deps(trim_dir)
    for gone in ("bin", "PySide6/opengl32sw.dll", "PySide6/Qt6Quick.dll", "PySide6/plugins/sqldrivers/qsqlite.dll"):
        assert not (trim_dir/gone).exists(), gone
    for kept in ("PySide6/Qt6Core.dll", "PySide6/QtWidgets.pyd", "PySide6/plugins/platforms/qwindows.dll",
                 "shiboken6/msvcp140.dll", "pyside6_essentials-6.12.1.dist-info/METADATA"):
        assert (trim_dir/kept).is_file(), kept
    sys.path.insert(0, str(root/"distribution"))
    import uninstall
    inv_files = uninstall.package_files(native_root)
    assert "island.py" in inv_files and ".deps/PySide6/QtWidgets.pyd" in inv_files
    assert not any(n.startswith("runtime/") for n in inv_files)
    print("Version, path validation, custom install dir, native install, prune, trim, rollback and upgrade OK")


def test_signed(td):
    raw = (root/"dist/update.json").read_bytes()
    info = core.manifest(raw)
    assert info["version"] == core.VERSION
    bad = json.loads(raw)
    bad["payload"] = base64.b64encode(base64.b64decode(bad["payload"]) + b" ").decode()
    reject(lambda: core.manifest(json.dumps(bad)))
    assert "setupSha256" not in info
    with (root/"dist"/core.ARCHIVE).open("rb") as stream:
        body = core.receive(stream, info, lambda pct: None)
    core.unpack(body, td/"unpacked")
    assert (td/"unpacked/updater.py").read_text(encoding="utf8") == (root/"updater.py").read_text(encoding="utf8")
    core.unpack(body, td/"unpacked-native", native=True)
    assert not (td/"unpacked-native/runtime").exists() and not (td/"unpacked-native/.deps").exists()
    assert not (td/"unpacked-native/licenses/package-files.txt").exists()
    for name in ("island.py", "autorun.py", "update_core.py", "wallpaper_data.py", "air_secret.py", "licenses/windows.lock", "extension/manifest.json"):
        assert (td/"unpacked-native"/name).is_file(), name
    for name in ("wincom.py", "uninstall.py", "Kenamic.ico", "licenses/package-files.txt", "air_secret.py"):
        assert (td/"unpacked"/name).is_file()
    assert not (td/"unpacked/preferences.ini").exists()
    with zipfile.ZipFile(io.BytesIO(body)) as z:
        names = set(z.namelist())
        for req in ("Kenamic/island.py", "Kenamic/autorun.py", "Kenamic/update_core.py", "Kenamic/updater.py",
                    "Kenamic/air.py", "Kenamic/licenses/LICENSE",
                    "Kenamic/wincom.py", "Kenamic/uninstall.py", "Cai-dat-Kenamic.cmd", "Huong-dan-su-dung.txt",
                    "Kenamic/runtime/pythonw.exe", "Kenamic/extension/manifest.json", "Kenamic/Kenamic.ico"):
            assert req in names, req
        for name in ("island.py", "air.py"):
            assert z.read("Kenamic/"+name).replace(b"\r\n", b"\n") == (root/name).read_bytes().replace(b"\r\n", b"\n")
        assert not any(n.startswith("HeiuNG/") for n in names)
        assert "Kenamic/air_secret.py" in names
        assert not any(n.endswith(".iqair_key") for n in names)
    body[0] ^= 1
    reject(lambda: core.validate(body, info))
    reject(lambda: core.receive(io.BytesIO(b"partial"), info, lambda pct: None))
    print("Signature, SHA-256, truncation, tampering and full extraction OK")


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
