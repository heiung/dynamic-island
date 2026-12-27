from pathlib import Path
import tempfile, sys, zipfile, subprocess, os, shutil, hashlib
here=Path(__file__).resolve().parent
root=here.parent
archive=root/"dist/Kenamic-Windows11-x64.zip"
with zipfile.ZipFile(archive) as z, tempfile.TemporaryDirectory(prefix="Bộ cài Kenamic ") as folder:
    base=Path(folder).resolve()
    assert z.testzip() is None
    names=z.namelist()
    print(len(names),"files, longest relative path",max(map(len,names)),flush=True)
    assert not any(n.endswith((".log",".lnk",".pyc","preferences.ini",".iqair_key","air_secret.py","air_cache.json")) for n in names)
    for folder in ("Kenamic", "HeiuNG"):
        for name in ("LICENSE", "PRIVACY.md", "CODE_SIGNING.md"):
            assert z.read(f"{folder}/licenses/{name}") == (root/name).read_bytes()
    for name in names:
        if name.endswith((".md",".txt",".ini",".py",".js",".cmd",".json","._pth")):
            data=z.read(name).lower()
            assert str(root).encode().lower() not in data and str(Path.home()).encode().lower() not in data,name
    assert set(n for n in names if "/" not in n)=={"Cai-dat.cmd","HUONG-DAN.txt"}
    for fn in root.glob("*.py"):
        assert z.read("Kenamic/"+fn.name)==fn.read_bytes(),fn
    for fn in (root/"extension").glob("*"):
        assert z.read("Kenamic/extension/"+fn.name)==fn.read_bytes(),fn
    z.extractall(base)
    app=base/"Kenamic"
    shutil.copyfile(here/"verify.py",app/"verify.py")
    env=os.environ.copy()
    env["PATH"]=env["SYSTEMROOT"]+"\\System32;"+env["SYSTEMROOT"]
    for name in ("PYTHONPATH","PYTHONHOME","QT_PLUGIN_PATH","QT_QPA_PLATFORM_PLUGIN_PATH","IQAIR_API_KEY"):
        env.pop(name,None)
    if "--ci" in sys.argv:
        env["KENAMIC_TEST_NO_HARDWARE"]="1"
    subprocess.run([app/"runtime/python.exe","-B",app/"verify.py"],cwd=base,env=env,check=True,timeout=70)
    shutil.copyfile(base/"test-installer.png",archive.parent/"Kenamic-Setup.png")
print("Archive verified.",hashlib.sha256(archive.read_bytes()).hexdigest())
