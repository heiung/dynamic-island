"""Transient local events. Never persist clipboard text or message previews."""
import os
import re
import ctypes as C
import time
import threading
import queue
from pathlib import Path
from ctypes import wintypes as W
import wincom
from PySide6.QtCore import QObject,Signal,QStandardPaths,QTimer,QFileSystemWatcher,Qt
from PySide6.QtGui import QImage,QPixmap,QIcon
from PySide6.QtWidgets import QApplication
from desktop import user,bounds

TEMP=(".tmp",".part",".crdownload",".download",".partial",".opdownload",".aria2",".filepart",".temp")
_SHELL_HOSTS=("shellexperiencehost.exe","shellhost.exe","explorer.exe")
_NOTIF_CLASSES=("Windows.UI.Core.CoreWindow","Windows.UI.Composition.DesktopWindowContentBridge",
                "XamlExplorerHostIslandWindow","ControlCenterWindow","WinUIDesktopWin32WindowClass")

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
    name=C.create_unicode_buffer(150)
    title=C.create_unicode_buffer(200)
    pid=W.DWORD()
    @C.WINFUNCTYPE(W.BOOL,W.HWND,W.LPARAM)
    def inspect(hwnd,_):
        if not user.IsWindowVisible(hwnd):
            return True
        user.GetClassNameW(hwnd,name,150)
        if name.value not in _NOTIF_CLASSES:
            return True
        user.GetWindowTextW(hwnd,title,200)
        low=title.value.lower()
        if not ("notification" in low or "thông báo" in low or "toast" in low):
            return True
        user.GetWindowThreadProcessId(hwnd,C.byref(pid))
        if wincom.proc_name(pid.value).lower() in _SHELL_HOSTS:
            result.append(hwnd)
        return True
    user.EnumWindows(inspect,0)
    return result

def zalo_toast(uia,cond_toast,cond_text,cond_edit,hwnd):
    win=uia.element_from_handle(hwnd)
    if not win:
        return None
    views=win.find_all(4,cond_toast,limit=5)
    if views:
        win.close()
        roots=views
    else:
        r=bounds(hwnd)
        if r.bottom-r.top>620 or "center" in win.name.lower():
            win.close()
            return None
        roots=[win]
    try:
        for root in roots:
            fields=root.find_all(4,cond_text,limit=16)
            try:
                if not fields or fields[0].name.strip().casefold()!="zalo":
                    continue
                lines=[f.name.strip() for f in fields[1:] if f.name.strip()][:2]
                if not lines:
                    continue
                edit=root.find_first(4,cond_edit)
                if edit and (edit.is_password or edit.is_offscreen or not edit.is_enabled):
                    edit.close()
                    edit=None
                return (" · ".join(lines))[:220],edit
            finally:
                for f in fields:
                    f.close()
    finally:
        for root in roots:
            root.close()
    return None

class Zalo(QObject):
    notice=Signal(str,bool)
    fallback=Signal()
    def __init__(self,parent):
        super().__init__(parent)
        self._enabled=True
        self.done=False
        self.actions=queue.Queue()
        self._wake=threading.Event()

    @property
    def enabled(self):
        return self._enabled

    @enabled.setter
    def enabled(self,value):
        flag=bool(value)
        if flag!=self._enabled:
            self._enabled=flag
            self._wake.set()

    def stop(self):
        self.done=True
        self._wake.set()

    def start(self):
        threading.Thread(target=self.monitor,daemon=True).start()

    def monitor(self):
        with wincom.coinit():
            uia=None
            c_view=c_content=cond_toast=cond_text=cond_edit=None
            try:
                last=None
                while not self.done:
                    if not self._enabled:
                        last=None
                        self._wake.wait(timeout=2.0)
                        self._wake.clear()
                        continue
                    try:
                        target=self.actions.get(timeout=1.2)
                    except queue.Empty:
                        target=None
                    if self.done or not self._enabled:
                        continue
                    hwnds=candidates()
                    match=None
                    if hwnds:
                        if uia is None:
                            uia=wincom.UIAutomation()
                            c_view=uia.prop_condition(30011,"ToastView")
                            c_content=uia.prop_condition(30011,"ToastContent")
                            cond_toast=uia.or_condition(c_view,c_content)
                            cond_text=uia.prop_condition(30003,50020)
                            cond_edit=uia.prop_condition(30003,50004)
                        for hwnd in hwnds:
                            try:
                                match=zalo_toast(uia,cond_toast,cond_text,cond_edit,hwnd)
                                if match:
                                    break
                            except Exception:
                                continue
                    edit=match[1] if match else None
                    try:
                        if target:
                            try:
                                if match and match[0]==target and edit:
                                    edit.set_focus()
                                else:
                                    self.fallback.emit()
                            except RuntimeError:
                                break
                            except Exception:
                                try:
                                    self.fallback.emit()
                                except RuntimeError:
                                    break
                        if match and last!=match[0]:
                            try:
                                self.notice.emit(match[0],bool(edit))
                            except RuntimeError:
                                break
                        last=match[0] if match else None
                    finally:
                        if edit:
                            edit.close()
            finally:
                for cond in (cond_edit,cond_text,cond_toast,c_content,c_view):
                    wincom.release(cond)
                if uia:
                    uia.close()
