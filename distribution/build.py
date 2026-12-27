"""Build a local offline distribution from the project's installed Python and .deps."""
from pathlib import Path
import sys, shutil, os, zipfile, re, subprocess, tempfile
from datetime import datetime

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
OUT=ROOT/"dist"
PY=Path(sys.base_prefix)
DEPS=ROOT/".deps"
assert sys.version_info[:2]==(3,14) and sys.maxsize>2**32
OUT.mkdir(exist_ok=True)
stage=Path(tempfile.mkdtemp(dir=OUT,prefix="pack-"))
app=stage/"Kenamic"
print(stage,flush=True)

def copy(src,dst):
    dst.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(src,dst)

def text(dst,body,bom=False):
    dst.parent.mkdir(parents=True,exist_ok=True)
    dst.write_text(body,encoding="utf-8-sig" if bom else "utf8")

for name in ("python.exe","pythonw.exe","python314.dll","python3.dll","vcruntime140.dll","vcruntime140_1.dll","LICENSE.txt"):
    copy(PY/name,app/"runtime"/name)
for path in (PY/"DLLs").iterdir():
    if path.suffix in (".pyd",".dll") and not path.name.startswith(("_tkinter","tcl","_remote_debugging")):
        copy(path,app/"runtime/DLLs"/path.name)
for path in (PY/"Lib").rglob("*.py"):
    rel=path.relative_to(PY/"Lib")
    if rel.parts[0] in ("site-packages","idlelib","turtledemo","ensurepip","venv","tkinter","test","_pyrepl") or "test" in rel.parts:
        continue
    copy(path,app/"runtime/Lib"/rel)
text(app/"runtime/python314._pth","Lib\nDLLs\n.\n..\n..\\.deps\n")
for path in DEPS.rglob("*"):
    rel=path.relative_to(DEPS)
    top=rel.parts[0]
    if "__pycache__" in rel.parts or not path.is_file():
        continue
    if top.endswith(".dist-info"):
        if "licen" in str(rel).lower() or path.name in ("METADATA","NOTICE","COPYING"):
            copy(path,app/".deps"/rel)
        continue
    if top not in ("comtypes","psutil","pycaw","PySide6","shiboken6","winrt","typing_extensions.py"):
        continue
    if path.suffix not in (".py",".pyd",".dll",".pywinrt"):
        continue
    if "test" in rel.parts or "tests" in rel.parts:
        continue
    if top=="comtypes" and "gen" in rel.parts and path.name!="__init__.py":
        continue
    if top=="PySide6":
        if len(rel.parts)>2:
            if not (rel.parts[1]=="plugins" and rel.parts[2] in ("imageformats","styles","platforms","iconengines") and path.name not in ("qpdf.dll","qdirect2d.dll")):
                continue
        elif path.name not in ("__init__.py","_config.py","_git_pyside_version.py","pyside6.abi3.dll","Qt6Core.dll","Qt6Widgets.dll","Qt6Gui.dll","Qt6Svg.dll","Qt6Test.dll","QtCore.pyd","QtGui.pyd","QtWidgets.pyd","QtTest.pyd") and not path.name.startswith(("msvcp","vcruntime","concrt")):
            continue
    if top=="shiboken6" and len(rel.parts)>2:
        continue
    copy(path,app/".deps"/rel)

for name in ("island.py","scenes.py","controls.py","media.py","alerts.py","desktop.py","extras.py","updater.py","update_core.py",
             "hardware.py","hub.py","panel_ui.py","lyrics.py","air.py","Kenamic.ico","requirements.txt","hanoi.png"):
    copy(ROOT/name,app/name)
iqair_key=os.environ.get("IQAIR_API_KEY","").strip()
if not iqair_key and (ROOT/".iqair_key").is_file():
    iqair_key=(ROOT/".iqair_key").read_text(encoding="utf-8").strip()
if not iqair_key:
    raise SystemExit("Missing IQAIR_API_KEY or .iqair_key")
text(app/"air_secret.py",f"IQAIR_API_KEY = {iqair_key!r}\n")
for name in ("manifest.json","bridge.js","read.js"):
    copy(ROOT/"extension"/name,app/"extension"/name)
copy(HERE/"installer.py",app/"installer.py")
for name in ("gpl-3.0.txt","lgpl-3.0.txt"):
    copy(HERE/name,app/"licenses"/name)
text(app/"licenses/NOTICE.txt","""Kenamic bundles unmodified, dynamically loaded Qt 6 / PySide6 / Shiboken 6.12.1
under LGPL 3.0. Library replacement and relinking are supported by the loose files
under .deps. See lgpl-3.0.txt and gpl-3.0.txt in this folder.
Qt source distribution https://download.qt.io/archive/qt/6.12/6.12.1/
Qt for Python source https://code.qt.io/cgit/pyside/pyside-setup.git/?h=v6.12.1
Python 3.14.7 license is in runtime/LICENSE.txt.
See .deps/*.dist-info for component metadata and licenses. See requirements.txt for versions.
""")
text(app/"defaults.ini","[General]\ntheme=1\nhistory=false\n")
readme=(ROOT/"README.md").read_text(encoding="utf-8")
intro="Kenamic chạy ngoại tuyến trên Windows 11 x64, có sẵn môi trường Python 3.14 và thư viện. Xem HUONG-DAN.txt để cài đặt hoặc gỡ ứng dụng.\n\n"
readme="# Kenamic\n\n"+intro+readme[readme.index("![Bốn mùa"):readme.index("## Gỡ cài đặt")]
readme=readme.replace(str(ROOT),r"%LOCALAPPDATA%\Programs\Kenamic").replace("Clipboard** mặc định tắt.","Clipboard** có thể bật hoặc tắt khi cài đặt.")
text(app/"README.md",readme)
guide=(HERE/"HUONG-DAN.txt").read_text(encoding="utf-8-sig")
text(stage/"HUONG-DAN.txt",guide,True)
text(app/"HUONG-DAN.txt",guide,True)
text(stage/"Cai-dat.cmd",'''@echo off
setlocal
pushd "%~dp0" || exit /b 1
if not exist "Kenamic\\runtime\\python.exe" (
    echo Hay giai nen toan bo tep ZIP truoc khi cai dat.
    pause
    exit /b 1
)
"Kenamic\\runtime\\python.exe" -B "Kenamic\\installer.py"
if errorlevel 1 pause
popd
''')

# Lightweight compatibility bridge so installed HeiuNG 1.1.x clients can upgrade in-place.
legacy=stage/"HeiuNG"
for name in ("island.py","scenes.py","controls.py","media.py","alerts.py","desktop.py","extras.py","updater.py","update_core.py",
             "hardware.py","hub.py","panel_ui.py","lyrics.py","air.py","air_secret.py","README.md","requirements.txt","hanoi.png","defaults.ini"):
    copy(app/name,legacy/name)
copy(app/"Kenamic.ico",legacy/"HeiuNG.ico")
for name in ("manifest.json","bridge.js","read.js"):
    copy(app/"extension"/name,legacy/"extension"/name)
copy(app/"runtime/pythonw.exe",legacy/"runtime/pythonw.exe")

archive=OUT/"Kenamic-Windows11-x64.zip"
with zipfile.ZipFile(archive.with_suffix(".tmp"),"w",zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for file in sorted(stage.rglob("*")):
        if file.is_file():
            z.write(file,file.relative_to(stage).as_posix())
archive.with_suffix(".tmp").replace(archive)
legacy_archive=OUT/"HeiuNG-Windows11-x64.zip"
shutil.copyfile(archive,legacy_archive)
print("ZIP:",archive,archive.stat().st_size,flush=True)
