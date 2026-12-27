"""Transient local events. Never persist clipboard text or message previews."""
import os
import re
import ctypes as C
import time
import threading
import queue
from pathlib import Path
from ctypes import wintypes as W
import comtypes.client as cc
import comtypes
from PySide6.QtCore import QObject,Signal,QStandardPaths,QTimer,QFileSystemWatcher,Qt
from PySide6.QtGui import QImage,QPixmap,QIcon
from PySide6.QtWidgets import QApplication
from desktop import user,bounds

TEMP=(".tmp",".part",".crdownload",".download",".partial",".opdownload",".aria2",".filepart",".temp")
class Downloads(QObject):
    complete=Signal(object)
    def __init__(self,parent=None):
        super().__init__(parent)
        self.watch=QFileSystemWatcher(self)
        self.watch.directoryChanged.connect(self.scan)
        self.timer=QTimer(self)
        self.timer.setInterval(1200)
        self.timer.timeout.connect(self.check)
        self.pending={}
        self.files=set()
        self.folder=None

    def start(self,path=""):
        if self.watch.directories():
            self.watch.removePaths(self.watch.directories())
        self.pending.clear()
        self.timer.stop()
        self.folder=Path(path or QStandardPaths.writableLocation(QStandardPaths.DownloadLocation))
        if not self.folder.is_dir():
            return
        self.files=self.names()
        self.watch.addPath(str(self.folder))

    def names(self):
        try:
            return {p for p in self.folder.iterdir() if not p.name.startswith((".","~")) and
                    not p.name.lower().endswith(TEMP) and p.name.lower()!="desktop.ini"}
        except OSError:
            return self.files

    def scan(self,*args):
        current=self.names()
        for path in current-self.files:
            if path.is_file():
                self.pending[path]=None
        self.files=current
        if self.pending:
            self.timer.start()

    def check(self):
        for path,prev in list(self.pending.items()):
            try:
                stat=path.stat()
                key=(stat.st_size,stat.st_mtime_ns)
                if key!=prev:
                    self.pending[path]=key
                    continue
                if any(Path(str(path)+ext).exists() for ext in TEMP):
                    continue
                # Exclusive read fails while a browser still holds its write handle.
                kernel=C.windll.kernel32
                kernel.CreateFileW.restype=W.HANDLE
                handle=kernel.CreateFileW(str(path),0x80000000,0,None,3,0,None)
                if handle==W.HANDLE(-1).value:
                    continue
                kernel.CloseHandle(W.HANDLE(handle))
                self.complete.emit(path)
                self.pending.pop(path,None)
            except OSError:
                self.pending.pop(path,None)
        if not self.pending:
            self.timer.stop()

class History(QObject):
    changed=Signal()
    def __init__(self,parent=None):
        super().__init__(parent)
        self.items=[]
        self.enabled=False
        self.clip=QApplication.clipboard()
        self.cleanup=QTimer(self)
        self.cleanup.setInterval(60000)
        self.cleanup.timeout.connect(self.expire)
        self.cleanup.start()
        self.clip.dataChanged.connect(self.capture)

    def expire(self):
        before=len(self.items)
        self.items[:]=[(stamp,data) for stamp,data in self.items if time.monotonic()-stamp<1800]
        if len(self.items)!=before:
            self.changed.emit()

    def clear(self):
        self.items.clear()
        self.changed.emit()

    def set_enabled(self,enabled):
        self.enabled=enabled
        if not enabled:
            self.clear()

    def capture(self):
        if self.enabled:
            self.collect(self.clip.mimeData())

    def collect(self,mime):
        if not self.enabled or not mime:
            return
        forms=" ".join(mime.formats()).lower()
        if any(k in forms for k in ("excludeclipboardcontentfrommonitorprocessing","canincludeinclipboardhistory",
              "canobtained","password","keepass","x-kde-passwordmanagerhint","confidential","bitwarden")):
            return
        if mime.hasImage():
            image=mime.imageData()
            if not isinstance(image,(QImage,QPixmap)) or image.isNull():
                return
            if isinstance(image,QPixmap):
                image=image.toImage()
            if image.sizeInBytes()>12*1024**2:
                return
            item=image.copy()
        elif mime.hasText():
            if mime.hasUrls() and any(url.isLocalFile() for url in mime.urls()):
                return
            item=mime.text()
            if not item.strip() or len(item)>16000 or re.fullmatch(r"\s*\d{4,8}\s*",item):
                return
            if re.search(r"(?i)(?:BEGIN .*PRIVATE KEY|password\s*[:=]|bearer\s+\S+|api[_ -]?key\s*[:=])",item):
                return
            self.items[:]=[(t,v) for t,v in self.items if v!=item]
        else:
            return
        self.items.insert(0,(time.monotonic(),item))
        self.items=self.items[:20]
        while sum(v.sizeInBytes() for _,v in self.items if isinstance(v,QImage))>32*1024**2:
            self.items.pop()
        self.changed.emit()

    def select(self,index):
        item=self.items[index][1]
        if isinstance(item,str):
            self.clip.setText(item)
        else:
            self.clip.setImage(item)

def candidates():
    # Only visible OS notification windows, never the message list inside Zalo.
    result=[]
    @C.WINFUNCTYPE(W.BOOL,W.HWND,W.LPARAM)
    def inspect(hwnd,_):
        if not user.IsWindowVisible(hwnd):
            return True
        name=C.create_unicode_buffer(150)
        user.GetClassNameW(hwnd,name,150)
        if name.value not in ("Windows.UI.Core.CoreWindow","Windows.UI.Composition.DesktopWindowContentBridge",
                               "XamlExplorerHostIslandWindow","ControlCenterWindow","WinUIDesktopWin32WindowClass"):
            return True
        title=C.create_unicode_buffer(200)
        user.GetWindowTextW(hwnd,title,200)
        if not any(k in title.value.lower() for k in ("notification","thông báo","toast")):
            return True
        pid=W.DWORD()
        user.GetWindowThreadProcessId(hwnd,C.byref(pid))
        try:
            import psutil
            if psutil.Process(pid.value).name().lower() in ("shellexperiencehost.exe","shellhost.exe","explorer.exe"):
                result.append(hwnd)
        except Exception:
            pass
        return True
    user.EnumWindows(inspect,0)
    return result

def zalo_toast(auto,hwnd):
    win=auto.ElementFromHandle(hwnd)
    # Scope each search to a single toast to avoid mixing senders.
    by_id=lambda name:auto.CreatePropertyCondition(30011,name)
    views=win.FindAll(4,auto.CreateOrCondition(by_id("ToastView"),by_id("ToastContent")))
    if views.Length:
        roots=[views.GetElement(i) for i in range(min(5,views.Length))]
    else:
        r=bounds(hwnd)
        if r.bottom-r.top>620 or "center" in win.CurrentName.lower():
            return
        roots=[win]
    for root in roots:
        texts=root.FindAll(4,auto.CreatePropertyCondition(30003,50020))
        fields=[texts.GetElement(i) for i in range(min(16,texts.Length))]
        if not fields or fields[0].CurrentName.strip().casefold()!="zalo":
            continue
        lines=[f.CurrentName.strip() for f in fields[1:] if f.CurrentName.strip()][:2]
        if not lines:
            continue
        edit=root.FindFirst(4,auto.CreatePropertyCondition(30003,50004))
        if edit and (edit.CurrentIsPassword or edit.CurrentIsOffscreen or not edit.CurrentIsEnabled):
            edit=None
        return (" · ".join(lines))[:220],edit

class Zalo(QObject):
    notice=Signal(str,bool)
    fallback=Signal()
    def __init__(self,parent):
        super().__init__(parent)
        self.enabled=True
        self.done=False
        self.actions=queue.Queue()

    def start(self):
        threading.Thread(target=self.monitor,daemon=True).start()

    def monitor(self):
        comtypes.CoInitializeEx(0)
        try:
            u=cc.GetModule("UIAutomationCore.dll")
            auto=cc.CreateObject(u.CUIAutomation,interface=u.IUIAutomation)
            last=None
            while not self.done:
                try:
                    target=self.actions.get(timeout=.85)
                except queue.Empty:
                    target=None
                if not self.enabled:
                    last=None
                    continue
                match=None
                for hwnd in candidates():
                    try:
                        match=zalo_toast(auto,hwnd)
                        if match:
                            break
                    except Exception:
                        continue
                if target:
                    try:
                        if match and match[0]==target and match[1]:
                            match[1].SetFocus()
                        else:
                            self.fallback.emit()
                    except Exception:
                        self.fallback.emit()
                if match and last!=match[0]:
                    self.notice.emit(match[0],bool(match[1]))
                last=match[0] if match else None
        finally:
            comtypes.CoUninitialize()
