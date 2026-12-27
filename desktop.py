"""Read the taskbar bounds in physical pixels, never modify Explorer."""
import ctypes as C
from ctypes import wintypes as W
import logging
import time
import threading
import wincom
from PySide6.QtCore import QObject,Signal

user=C.windll.user32
user.GetForegroundWindow.restype=W.HWND
user.FindWindowW.restype=W.HWND
user.GetWindowRect.argtypes=[W.HWND,C.POINTER(W.RECT)]
user.SetWindowPos.argtypes=[W.HWND,W.HWND,C.c_int,C.c_int,C.c_int,C.c_int,W.UINT]
user.GetClassNameW.argtypes=[W.HWND,W.LPWSTR,C.c_int]

def on_top(widget):
    user.SetWindowPos(int(widget.winId()), -1,0,0,0,0,0x13)

def bounds(hwnd):
    r=W.RECT()
    user.GetWindowRect(hwnd,C.byref(r))
    return r

def fullscreen():
    hwnd=user.GetForegroundWindow()
    r=bounds(hwnd)
    name=C.create_unicode_buffer(128)
    user.GetClassNameW(hwnd,name,128)
    return (r.left<=0 and r.top<=0 and r.bottom>=user.GetSystemMetrics(1) and
            r.right>=user.GetSystemMetrics(0) and name.value not in
            ('WorkerW','Progman','Shell_TrayWnd','Windows.UI.Core.CoreWindow'))

def animations():
    flag=W.BOOL()
    return bool(user.SystemParametersInfoW(0x1042,0,C.byref(flag),0) and flag.value)

class Dock(QObject):
    layout=Signal(int,int,int)
    def start(self):
        self.stopping=False
        threading.Thread(target=self.measure,daemon=True).start()

    def measure(self):
        with wincom.coinit():
            uia=None
            start_cond=None
            try:
                uia=wincom.UIAutomation()
                start_cond=uia.prop_condition(30011,"StartButton")
                last_tray_rect=None
                last_emitted=None
                ticks=0
                while not self.stopping:
                    try:
                        tray=user.FindWindowW("Shell_TrayWnd",None)
                        r=bounds(tray)
                        if tray and r.bottom-r.top>15 and r.top>0 and r.top<user.GetSystemMetrics(1)-12:
                            rect_key=(tray,r.left,r.top,r.right,r.bottom)
                            if rect_key!=last_tray_rect or ticks%3==0:
                                taskbar=uia.element_from_handle(tray)
                                start=None
                                try:
                                    if taskbar:
                                        start=taskbar.find_first(4,start_cond)
                                    if start:
                                        val=(r.top,r.bottom-r.top,start.bounding_rect.left)
                                    else:
                                        val=(0,0,0)
                                finally:
                                    if start:
                                        start.close()
                                    if taskbar:
                                        taskbar.close()
                                last_tray_rect=rect_key
                                last_emitted=val
                                self.layout.emit(*val)
                        else:
                            last_tray_rect=None
                            if last_emitted!=(0,0,0):
                                last_emitted=(0,0,0)
                                self.layout.emit(0,0,0)
                    except RuntimeError:
                        break
                    except Exception:
                        last_tray_rect=None
                        if last_emitted!=(0,0,0):
                            last_emitted=(0,0,0)
                            try:
                                self.layout.emit(0,0,0)
                            except RuntimeError:
                                break
                    ticks+=1
                    time.sleep(1.5)
            except Exception:
                logging.exception("Cannot locate Start")
            finally:
                wincom.release(start_cond)
                if uia:
                    uia.close()
