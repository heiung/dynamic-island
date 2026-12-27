from pathlib import Path
import tempfile, sys, zipfile, subprocess, os, shutil, hashlib
here=Path(__file__).resolve().parent
root=here.parent
archive=root/"dist/HeiuNG-Windows11-x64.zip"
with zipfile.ZipFile(archive) as z, tempfile.TemporaryDirectory(prefix="Bộ cài HeiuNG ") as folder:
    base=Path(folder)
    assert z.testzip() is None
    names=z.namelist()
    print(len(names),"files, longest relative path",max(map(len,names)),flush=True)
    assert not any(n.endswith((".log",".lnk",".pyc","preferences.ini")) for n in names)
    for name in names:
        if name.endswith((".md",".txt",".ini",".py",".js",".cmd",".json","._pth")):
            data=z.read(name).lower()
            assert str(root).encode().lower() not in data and str(Path.home()).encode().lower() not in data,name
    assert set(n for n in names if "/" not in n)=={"Cai-dat.cmd","HUONG-DAN.txt"}
    for fn in root.glob("*.py"):
        assert z.read("HeiuNG/"+fn.name)==fn.read_bytes(),fn
    for fn in (root/"extension").glob("*"):
        assert z.read("HeiuNG/extension/"+fn.name)==fn.read_bytes(),fn
    z.extractall(base)
    app=base/"HeiuNG"
    shutil.copyfile(here/"verify.py",app/"verify.py")
    env=os.environ.copy()
    env["PATH"]=env["SYSTEMROOT"]+"\\System32;"+env["SYSTEMROOT"]
    for name in ("PYTHONPATH","PYTHONHOME","QT_PLUGIN_PATH","QT_QPA_PLATFORM_PLUGIN_PATH"):
        env.pop(name,None)
    subprocess.run([app/"runtime/python.exe","-B",app/"verify.py"],cwd=base,env=env,check=True,timeout=70)
    shutil.copyfile(base/"test-installer.png",archive.parent/"HeiuNG-Setup.png")
print("Archive verified.",hashlib.sha256(archive.read_bytes()).hexdigest())
