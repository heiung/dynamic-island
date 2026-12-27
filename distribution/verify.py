"""Exercise the installer in a disposable prefix; no writes to actual Windows shortcut folders."""
import sys
from pathlib import Path
import tempfile
import subprocess
import os
source=Path(__file__).resolve().parent
assert sys.flags.isolated
assert all(Path(folder).resolve().is_relative_to(source) for folder in sys.path)
if len(sys.argv)==1:
    from installer import Setup, install, shortcut
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QSettings,QTimer
import comtypes.client as cc
app=QApplication([])
app.setQuitOnLastWindowClosed(False)
if len(sys.argv)==1:
    window=Setup()
    assert window.grab().save(str(source.parent/"test-installer.png"))
    import shutil
    with tempfile.TemporaryDirectory(prefix="Kenamic cài thử ") as td:
        base=Path(td).resolve()
        prefix=base/"Chương trình"/"Kenamic"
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
    print("Installer, relocation, update, shortcuts and settings verified.")
else:
    import island, air, comtypes, asyncio
    from hub import Panel
    from hardware import endpoints,display,power
    from media import Manager
    from desktop import Dock
    import winrt.windows.media.control, winrt.windows.devices.geolocation, pycaw, psutil, PySide6
    import threading
    assert all(Path(pkg.__file__).resolve().is_relative_to(source) for pkg in (pycaw,psutil,comtypes,PySide6,island,air,winrt.windows.media.control,winrt.windows.devices.geolocation))
    assert not air.api_key()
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
