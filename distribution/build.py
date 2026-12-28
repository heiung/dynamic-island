"""Build a local offline distribution from the project's installed Python and .deps."""
from pathlib import Path
import os, sys, shutil, zipfile, tempfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
OUT=Path(os.environ.get("KENAMIC_DIST",ROOT/"dist"))
PY=Path(sys.base_prefix)
DEPS=ROOT/".deps"
assert sys.version_info[:2]==(3,14) and sys.maxsize>2**32
OUT.mkdir(parents=True,exist_ok=True)
stage=Path(tempfile.mkdtemp(dir=OUT,prefix="pack-"))
app=stage/"Kenamic"
print(stage,flush=True)

def copy(src,dst):
    dst.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(src,dst)

def text(dst,body,bom=False):
    dst.parent.mkdir(parents=True,exist_ok=True)
    dst.write_text(body,encoding="utf-8-sig" if bom else "utf8",newline="\r\n")

for name in ("python.exe","pythonw.exe","python314.dll","python3.dll","vcruntime140.dll","vcruntime140_1.dll","LICENSE.txt"):
    copy(PY/name,app/"runtime"/name)
for path in (PY/"DLLs").iterdir():
    if (path.suffix in (".pyd",".dll") and path.name not in ("_sqlite3.pyd","sqlite3.dll",
            "_ssl.pyd","_hashlib.pyd","libssl-3.dll","libcrypto-3.dll","libtommath.dll","zlib1.dll")
            and not path.name.startswith(("_tkinter","tcl","tk8","_remote_debugging","_test","_ctypes_test"))):
        copy(path,app/"runtime/DLLs"/path.name)
for path in (PY/"Lib").rglob("*.py"):
    rel=path.relative_to(PY/"Lib")
    if rel.parts[0] in ("site-packages","idlelib","turtledemo","ensurepip","venv","tkinter","test","_pyrepl","sqlite3","pydoc_data","unittest","turtle.py","antigravity.py") or "test" in rel.parts:
        continue
    copy(path,app/"runtime/Lib"/rel)
text(app/"runtime/python314._pth","Lib\nDLLs\n.\n..\n..\\.deps\n")
packages={line.split("==")[0].lower().replace("-","_").replace(".","_") for line in (ROOT/"requirements.txt").read_text().splitlines() if "==" in line}
for path in DEPS.rglob("*"):
    rel=path.relative_to(DEPS)
    top=rel.parts[0]
    if "__pycache__" in rel.parts or not path.is_file():
        continue
    if top.endswith(".dist-info"):
        if top.split("-")[0].lower() not in packages:
            continue
        if "licen" in str(rel).lower() or path.name in ("METADATA","NOTICE","COPYING"):
            copy(path,app/".deps"/rel)
        continue
    if top not in ("comtypes","PySide6","shiboken6","winrt","typing_extensions.py"):
        continue
    if path.suffix not in (".py",".pyd",".dll",".pywinrt"):
        continue
    if "test" in rel.parts or "tests" in rel.parts:
        continue
    if top=="comtypes" and "gen" in rel.parts and path.name!="__init__.py":
        continue
    # Python supplies vcruntime in runtime/. PySide6 adds shiboken6 to its DLL
    # search path before importing Qt, so both can use the same MSVC libraries.
    if top in ("shiboken6","PySide6") and path.name.lower().startswith(
            ("vcruntime", "vccorlib", "vcamp", "vcomp", "concrt")):
        continue
    if top=="PySide6":
        if len(rel.parts)>2:
            if not (rel.parts[1]=="plugins" and path.name in ("qwindows.dll","qmodernwindowsstyle.dll","qico.dll","qjpeg.dll","qgif.dll","qwebp.dll")):
                continue
        elif path.name not in ("__init__.py","_config.py","_git_pyside_version.py","pyside6.abi3.dll","Qt6Core.dll","Qt6Widgets.dll","Qt6Gui.dll","QtCore.pyd","QtGui.pyd","QtWidgets.pyd"):
            continue
    if top=="shiboken6" and len(rel.parts)>2:
        continue
    copy(path,app/".deps"/rel)

for name in ("island.py","autorun.py","scenes.py","controls.py","media.py","alerts.py","desktop.py","extras.py","updater.py","update_core.py",
             "hardware.py","hub.py","panel_ui.py","air.py","wincom.py","windows_http.py","requirements.txt"):
    copy(ROOT/name,app/name)
# Older native and ZIP updaters both accept top-level Python resources.
# Let Qt encode the gallery once, so installs need neither loose assets nor a new codec.
sys.path[:0]=[str(ROOT),str(DEPS)]
from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtGui import QImage
from scenes import THEMES
resources={}
for scene in THEMES:
    image=QImage(str(ROOT/"assets"/"scenes"/(scene.key+".png")))
    if image.isNull():
        raise ValueError(f"Missing wallpaper: {scene.key}")
    image=image.scaled(880,384,Qt.IgnoreAspectRatio,Qt.SmoothTransformation)
    buffer=QBuffer()
    buffer.open(QIODevice.WriteOnly)
    if not image.save(buffer,"WEBP",94):
        raise ValueError(f"Failed to encode {scene.key}")
    resources[scene.key]=bytes(buffer.data().toBase64())
text(app/"wallpaper_data.py","IMAGES = "+repr(resources)+"\n")

iqair_key=os.environ.get("IQAIR_API_KEY","").strip()
if not iqair_key and (ROOT/".iqair_key").is_file():
    iqair_key=(ROOT/".iqair_key").read_text(encoding="utf-8").strip()
if iqair_key:
    text(app/"air_secret.py",f"IQAIR_API_KEY = {iqair_key!r}\n")
elif os.environ.get("KENAMIC_ALLOW_NO_IQAIR_KEY")!="1":
    raise SystemExit("Missing IQAIR_API_KEY or .iqair_key")
for name in ("LICENSE","PRIVACY.md","CODE_SIGNING.md"):
    copy(ROOT/name,app/"licenses"/name)
for name in ("manifest.json","bridge.js","read.js"):
    copy(ROOT/"extension"/name,app/"extension"/name)
copy(ROOT/"assets/Kenamic.ico",app/"Kenamic.ico")
copy(HERE/"installer.py",app/"installer.py")
copy(HERE/"uninstall.py",app/"uninstall.py")
for name in ("gpl-3.0.txt","lgpl-3.0.txt","windows.lock"):
    copy(HERE/name,app/"licenses"/name)
text(app/"licenses/NOTICE.txt","""Kenamic bundles unmodified, dynamically loaded Qt 6 / PySide6 / Shiboken 6.12.1
under LGPL 3.0. Library replacement and relinking are supported by the loose files
under .deps. See lgpl-3.0.txt and gpl-3.0.txt in this folder.
Qt source distribution https://download.qt.io/archive/qt/6.12/6.12.1/
Qt for Python source https://code.qt.io/cgit/pyside/pyside-setup.git/?h=v6.12.1
Python 3.14.7 license is in runtime/LICENSE.txt.
See .deps/*.dist-info for component metadata and licenses. See requirements.txt for versions.
""")
text(app/"defaults.ini","[General]\nwallpaper=khue-van-cac\nwallpaperDaily=false\nhistory=false\n")
readme=(ROOT/"README.md").read_text(encoding="utf-8")
text(app/"README.md","# Kenamic\n\n"+readme[readme.index("## Thời tiết"):readme.index("## Kiểm tra")])
guide="Huong-dan-su-dung.txt"
text(stage/guide,(HERE/guide).read_text(encoding="utf-8-sig"),True)
copy(stage/guide,app/guide)
text(stage/"Cai-dat-Kenamic.cmd",(HERE/"Cai-dat-Kenamic.cmd").read_text(encoding="utf8"))
# List only program files. Never include preferences, keys, lyrics or unrelated user files.
inventory=app/"licenses/package-files.txt"
files=[f.relative_to(app).as_posix() for f in app.rglob("*") if f.is_file() and f.name!="installer.py"]
text(inventory,"\n".join(sorted(files)+["licenses/package-files.txt"])+"\n")

archive=OUT/"Kenamic-Windows11-x64.zip"
with zipfile.ZipFile(archive.with_suffix(".tmp"),"w",zipfile.ZIP_DEFLATED,compresslevel=9) as z:
    for file in sorted(stage.rglob("*")):
        if file.is_file():
            z.write(file,file.relative_to(stage).as_posix())
archive.with_suffix(".tmp").replace(archive)
print("ZIP:",archive,archive.stat().st_size,flush=True)
