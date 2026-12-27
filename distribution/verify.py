"""Exercise the installer in a disposable prefix; no writes to actual Windows shortcut folders."""
import sys
from pathlib import Path
import tempfile
import subprocess
import os
import hashlib
source=Path(__file__).resolve().parent
assert sys.flags.isolated
assert all(Path(folder).resolve().is_relative_to(source) for folder in sys.path)
if len(sys.argv)==1:
    from installer import Setup, install, shortcut
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QSettings,QTimer
app=QApplication([])
app.setQuitOnLastWindowClosed(False)
if len(sys.argv)==1:
    window=Setup()
    assert window.grab().save(str(source.parent/"test-installer.png"))
    import shutil
    with tempfile.TemporaryDirectory(prefix="Kenamic cài thử ") as td:
        base=Path(td).resolve()
        prefix=base/"Chương trình"/"Programs"/"Kenamic"
        folders={f:base/f for f in ("Programs","Startup","Desktop")}
        install(prefix,folders,True,True,True)
        for key in folders:
            link=shortcut(folders[key]/"Kenamic.lnk")
            assert Path(link.GetPath(0)).samefile(prefix/"runtime/pythonw.exe")
            assert link.GetArguments() == f'-B "{prefix / "island.py"}"'
            assert Path(link.GetWorkingDirectory()).samefile(prefix)
        assert (prefix/"extension/manifest.json").exists()
        shutil.copyfile(__file__,prefix/"verify.py")
        subprocess.run([prefix/"runtime/pythonw.exe","-B",prefix/"verify.py","--installed"],cwd=prefix,check=True,timeout=45)
        install(prefix,folders,False,False,False,offline=True)
        assert not (folders["Startup"]/"Kenamic.lnk").exists()
        prefs=QSettings(str(prefix/"preferences.ini"),QSettings.IniFormat)
        assert not prefs.value("history",True,type=bool)
        assert not prefs.value("checkUpdates",True,type=bool)
        assert prefs.value("location_consent")=="deny"
        from uninstall import REMOVE_LINK, owned_links, package_files, cleanup_command
        remove=folders["Programs"]/REMOVE_LINK
        assert shortcut(remove).GetArguments()==f'-B "{prefix / "uninstall.py"}"'
        assert (prefix/REMOVE_LINK).is_file()
        lyrics=prefix/"lyrics/personal.lrc"
        lyrics.write_bytes(b"ok")
        (prefix/".iqair_key").write_bytes(b"test")
        (prefix/"custom.txt").touch()
        inventory=prefix/"licenses/package-files.txt"
        original=inventory.read_bytes()
        for bad in ("../other.py","lyrics/personal.lrc","preferences.ini","C:/outside",".deps/../../evil"):
            inventory.write_bytes(original+bad.encode())
            try:
                package_files(prefix)
            except ValueError:
                pass
            else:
                raise AssertionError(bad)
        inventory.write_bytes(original)
        files=package_files(prefix)
        from installer import make_shortcut
        make_shortcut(source,folders["Desktop"]/"Kenamic.lnk")
        links=list(owned_links(prefix,folders))
        assert len(links)==4,links
        for link in links:
            link.unlink()
        env=dict(os.environ,LOCALAPPDATA=str(prefix.parent.parent),KENAMIC_PARENT="2147483646",
                 KENAMIC_INVENTORY=hashlib.sha256(original).hexdigest(),KENAMIC_NOTIFY="")
        subprocess.run(cleanup_command(),env=env,cwd=base,check=True,timeout=30)
        assert not any((prefix/n).exists() for n in files)
        assert (folders["Desktop"]/"Kenamic.lnk").exists()
        assert lyrics.read_bytes()==b"ok" and (prefix/"preferences.ini").exists()
        assert (prefix/".iqair_key").read_bytes()==b"test" and (prefix/"custom.txt").exists()
    print("Install, relocation, reinstall, shortcuts, preferences and safe removal verified.")
else:
    import island, air, wincom, asyncio, ssl, urllib.request
    from hub import Panel
    from hardware import endpoints,display,power
    from media import Manager
    from desktop import Dock
    import winrt.windows.media.control, winrt.windows.devices.geolocation, PySide6
    import threading
    assert all(Path(pkg.__file__).resolve().is_relative_to(source) for pkg in (wincom,PySide6,island,air,winrt.windows.media.control,winrt.windows.devices.geolocation))
    assert not any(name in sys.modules for name in ("comtypes","pycaw","psutil"))
    assert not air.api_key()
    assert not island.QIcon(str(island.icon_file())).pixmap(32,32).isNull()
    b=island.Island()
    b.settings.setValue("location_consent","deny")
    assert b.settings.value("history",False,type=bool)
    b.hub.panel=Panel(b.hub)
    for i in range(4):
        b.theme=i
        assert not b.grab().isNull()
        b.card.amount=1
        assert not b.card.grab().isNull()
    for i in range(5):
        b.hub.panel.tab(i)
        assert not b.hub.panel.grab().isNull()
    if os.environ.get("KENAMIC_TEST_NO_HARDWARE") == "1":
        sys.exit(0)
    dock=[]
    media=[]
    b.dock.layout.connect(lambda *args:dock.append(args))
    b.dock.start()
    b.media.update.connect(lambda tr:media.append(True))
    threading.Thread(target=b.media.worker,daemon=True).start()
    b.hub.hardware.start()
    QTimer.singleShot(3500,app.quit)
    app.exec()
    b.media.stopping=True
    b.dock.stopping=True
    b.hub.stop()
    assert media and dock and b.hub.data and b.hub.data['brightness'] is not None
    print("Bundled runtime:",sys.version.split()[0],"Qt",PySide6.__version__,"media",len(media),"dock",len(dock),"devices",len(b.hub.data["outputs"]))
