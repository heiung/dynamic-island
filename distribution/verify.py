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
    import shutil, autorun
    with tempfile.TemporaryDirectory(prefix="Kenamic cài thử ") as td:
        base=Path(td).resolve()
        prefix=base/"Chương trình"/"Programs"/"Kenamic"
        folders={f:base/f for f in ("Programs","Startup","Desktop")}
        task = autorun.LogonTask(prefix)
        assert task.find() is None
        try:
            install(prefix,folders,True,True,True)
            assert not (folders["Startup"]/"Kenamic.lnk").exists()
            assert autorun.enabled(prefix)
            action=task.find().Definition.Actions.Item(1)
            assert Path(action.Path).samefile(prefix/"runtime/pythonw.exe")
            assert action.Arguments == f'-B "{prefix / "island.py"}"'
            assert Path(action.WorkingDirectory).samefile(prefix)
        finally:
            if task.find():
                autorun.configure(prefix,False,folders["Startup"]/"Kenamic.lnk")
        for key in ("Programs","Desktop"):
            link=shortcut(folders[key]/"Kenamic.lnk")
            assert Path(link.GetPath(0)).samefile(prefix/"runtime/pythonw.exe")
            assert link.GetArguments() == f'-B "{prefix / "island.py"}"'
            assert Path(link.GetWorkingDirectory()).samefile(prefix)
        assert (prefix/"extension/manifest.json").exists()
        shutil.copyfile(__file__,prefix/"verify.py")
        subprocess.run([prefix/"runtime/pythonw.exe","-B",prefix/"verify.py","--installed"],cwd=prefix,check=True,timeout=45)
        (prefix/"old_module.py").write_bytes(b"obsolete")
        (prefix/"keep_me.txt").write_bytes(b"user-data")
        inv_path=prefix/"licenses/package-files.txt"
        inv_path.write_text(inv_path.read_text(encoding="utf8")+"old_module.py\n",encoding="utf8")
        try:
            autorun.configure(prefix,True,folders["Startup"]/"Kenamic.lnk")
            install(prefix,folders,False,False,False,offline=True)
            assert task.find() is None
        finally:
            if task.find():
                autorun.configure(prefix,False,folders["Startup"]/"Kenamic.lnk")
        assert not (prefix/"old_module.py").exists(), "Obsolete program file was not removed on reinstall"
        assert (prefix/"keep_me.txt").read_bytes()==b"user-data", "Personal file was removed on reinstall"
        assert not (folders["Startup"]/"Kenamic.lnk").exists()
        prefs=QSettings(str(prefix/"preferences.ini"),QSettings.IniFormat)
        assert not prefs.value("history",True,type=bool)
        assert not prefs.value("checkUpdates",True,type=bool)
        assert prefs.value("location_consent")=="deny"
        from uninstall import REMOVE_LINK, owned_links, package_files, cleanup_command
        remove=folders["Programs"]/REMOVE_LINK
        assert shortcut(remove).GetArguments()==f'-B "{prefix / "uninstall.py"}"'
        assert (prefix/REMOVE_LINK).is_file()
        (prefix/"lyrics").mkdir(exist_ok=True)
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
        # Verify native-Python installs (without runtime/pythonw.exe) also validate and track shortcuts.
        native=base/"native"
        (native/"licenses").mkdir(parents=True)
        for fn in ("island.py","wincom.py","uninstall.py","Kenamic.ico"):
            (native/fn).write_bytes(b"ok")
        (native/"licenses/package-files.txt").write_text("island.py\nwincom.py\nuninstall.py\nKenamic.ico\nlicenses/package-files.txt\n",encoding="utf8")
        native_folders={f:base/("n-"+f) for f in ("Programs","Startup","Desktop")}
        for nf in native_folders.values():
            nf.mkdir(parents=True)
        assert "island.py" in package_files(native)
        make_shortcut(native,native_folders["Desktop"]/"Kenamic.lnk")
        assert len(list(owned_links(native,native_folders)))==1
    print("Install, relocation, reinstall, shortcuts, preferences and safe removal verified.")
else:
    import island, air, wincom, asyncio, windows_http
    from hub import Panel
    from hardware import endpoints,display,power
    from media import Manager
    from desktop import Dock
    import winrt.windows.media.control, winrt.windows.devices.geolocation, PySide6
    import threading
    assert all(Path(pkg.__file__).resolve().is_relative_to(source) for pkg in (windows_http,wincom,PySide6,island,air,winrt.windows.media.control,winrt.windows.devices.geolocation))
    assert not any(name in sys.modules for name in ("comtypes","pycaw","psutil"))
    if (source/"air_secret.py").is_file():
        assert bool(air.api_key()), "Bundled IQAir API key unreadable"
    elif os.environ.get("KENAMIC_ALLOW_NO_IQAIR_KEY") == "1":
        assert not air.api_key()
    else:
        raise AssertionError("Bundled air_secret.py missing")
    # The local caption transport must still work without an OpenSSL dependency.
    async def verify_captions():
        import media, json
        receiver=media.Media()
        async with await asyncio.start_server(receiver._handle_caption, "127.0.0.1", 0) as server:
            port=server.sockets[0].getsockname()[1]
            reader,writer=await asyncio.open_connection("127.0.0.1",port)
            body=json.dumps(dict(title="Example", artist="Test", line="Caption", site="YouTube")).encode()
            headers=(f"POST /line HTTP/1.1\r\nHost: 127.0.0.1:{media.PORT}\r\nOrigin: {media.ORIGIN}\r\n"
                     f"Content-Type: application/json\r\nContent-Length: {len(body)}\r\n\r\n")
            writer.write(headers.encode()+body)
            await writer.drain()
            assert (await reader.readline()).startswith(b"HTTP/1.1 204")
            assert receiver.caption[2]=="Caption"
            writer.close()
            await writer.wait_closed()
    asyncio.run(asyncio.wait_for(verify_captions(),5))
    assert not island.QIcon(str(island.icon_file())).pixmap(32,32).isNull()
    b=island.Island()
    b.settings.setValue("location_consent","deny")
    assert b.settings.value("history",False,type=bool)
    b.hub.panel=Panel(b.hub)
    assert len(island.THEMES)==18
    gallery=b.hub.panel.gallery
    assert len(gallery.group)==18 and len(gallery.strip.buttons)==5
    for index in (1,2,3,4,0):
        gallery.tab(index)
        assert not gallery.grab().isNull()
    gallery.slider.setValue(gallery.slider.maximum())
    assert gallery.slider.value()>0 and not gallery.grab().isNull()
    for i in range(len(island.THEMES)):
        b.theme=i
        assert not island.illustration(i).isNull()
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
