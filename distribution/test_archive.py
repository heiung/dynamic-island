from pathlib import Path
import tempfile, sys, zipfile, subprocess, os, shutil, hashlib
here=Path(__file__).resolve().parent
root=here.parent
archive=Path(os.environ.get("KENAMIC_DIST",root/"dist"))/"Kenamic-Windows11-x64.zip"
with zipfile.ZipFile(archive) as z, tempfile.TemporaryDirectory(prefix="Bộ cài Kenamic ") as folder:
    base=Path(folder).resolve()
    assert z.testzip() is None
    assert "Kenamic/wallpaper_data.py" in z.namelist()
    names=z.namelist()
    def check_text(name, path):
        # Git can check out the same text with LF or CRLF on different Windows machines.
        assert z.read(name).replace(b"\r\n", b"\n") == path.read_bytes().replace(b"\r\n", b"\n"), name
    print(len(names),"files, longest relative path",max(map(len,names)),flush=True)
    assert not any(n.endswith((".log",".lnk",".pyc","preferences.ini",".iqair_key","air_cache.json")) for n in names)
    allow_no_key = os.environ.get("KENAMIC_ALLOW_NO_IQAIR_KEY") == "1"
    if not allow_no_key:
        assert "Kenamic/air_secret.py" in names
    for name in ("LICENSE", "PRIVACY.md", "CODE_SIGNING.md"):
        check_text(f"Kenamic/licenses/{name}",root/name)
    check_text("Kenamic/licenses/windows.lock",here/"windows.lock")
    assert not any(n.startswith("HeiuNG/") or n == "HeiuNG" for n in names)
    assert {n.split("/", 1)[0] for n in names if "/" in n} == {"Kenamic"}
    for name in names:
        if name.endswith((".md",".txt",".ini",".py",".js",".cmd",".json","._pth")):
            data=z.read(name).lower()
            assert str(root).encode().lower() not in data and str(Path.home()).encode().lower() not in data,name
    assert len(names)==len(set(names))
    assert {n for n in names if "/" not in n}=={"Cai-dat-Kenamic.cmd","Huong-dan-su-dung.txt"}
    assert z.read("Huong-dan-su-dung.txt").startswith(b"\xef\xbb\xbf")
    assert z.read("Kenamic/Kenamic.ico") == (root/"assets/Kenamic.ico").read_bytes()
    for fn in ("Cai-dat-Kenamic.cmd","Huong-dan-su-dung.txt"):
        check_text(fn,here/fn)
    assert z.read("Kenamic/Huong-dan-su-dung.txt")==z.read("Huong-dan-su-dung.txt")
    for line in (root/"requirements.txt").read_text().splitlines():
        package=line.split("==")[0].lower().replace("-","_").replace(".","_")
        assert any(n.lower().startswith(f"kenamic/.deps/{package}-") and n.endswith("/METADATA") for n in names),package
    for fn in ("installer.py","uninstall.py"):
        check_text("Kenamic/"+fn,here/fn)
    inventory=set(z.read("Kenamic/licenses/package-files.txt").decode().splitlines())
    assert inventory=={n[8:] for n in names if n.startswith("Kenamic/") and n!="Kenamic/installer.py"}
    assert not any(n.endswith(("Kenamic.exe","Qt6Test.dll","QtTest.pyd","Qt6Svg.dll","sqlite3.dll","_sqlite3.pyd",
                               "libcrypto-3.dll","libssl-3.dll","_ssl.pyd","_hashlib.pyd","libtommath.dll","zlib1.dll",
                               "logo.png","cover.png","hanoi.png")) or "/pycaw" in n or "/psutil" in n for n in names)
    for fn in root.glob("*.py"):
        check_text("Kenamic/"+fn.name,fn)
    for fn in (root/"extension").glob("*"):
        if not fn.is_file():
            continue
        check_text("Kenamic/extension/"+fn.name,fn)
    z.extractall(base)
    preview=base/"preview"
    preview.mkdir()
    shutil.copyfile(base/"Cai-dat-Kenamic.cmd",preview/"Cai-dat-Kenamic.cmd")
    result=subprocess.run([os.environ["COMSPEC"],"/d","/c","Cai-dat-Kenamic.cmd"],cwd=preview,
                          input=b"x",capture_output=True,timeout=10)
    assert result.returncode==1 and "Giải nén tất cả".encode() in result.stdout, result
    app=base/"Kenamic"
    shutil.copyfile(here/"verify.py",app/"verify.py")
    env=os.environ.copy()
    env["PATH"]=env["SYSTEMROOT"]+"\\System32;"+env["SYSTEMROOT"]
    for name in ("PYTHONPATH","PYTHONHOME","QT_PLUGIN_PATH","QT_QPA_PLATFORM_PLUGIN_PATH","IQAIR_API_KEY"):
        env.pop(name,None)
    if allow_no_key:
        env["KENAMIC_ALLOW_NO_IQAIR_KEY"]="1"
    else:
        env.pop("KENAMIC_ALLOW_NO_IQAIR_KEY",None)
    if "--ci" in sys.argv:
        env["KENAMIC_TEST_NO_HARDWARE"]="1"
    subprocess.run([app/"runtime/python.exe","-B",app/"verify.py"],cwd=base,env=env,check=True,timeout=120)
    shutil.copyfile(base/"test-installer.png",archive.parent/"installer-preview.png")
print("Archive verified.",hashlib.sha256(archive.read_bytes()).hexdigest())
