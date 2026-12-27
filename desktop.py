"""Read the taskbar bounds in physical pixels, never modify Explorer."""
import ctypes as C
from ctypes import wintypes as W
import logging
import threading
import time
import comtypes.client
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
        comtypes.CoInitializeEx(0)
        try:
            module=comtypes.client.GetModule("UIAutomationCore.dll")
            automation=comtypes.client.CreateObject(module.CUIAutomation,interface=module.IUIAutomation)
            start_id=automation.CreatePropertyCondition(30011,"StartButton")
            while not self.stopping:
                try:
                    tray=user.FindWindowW("Shell_TrayWnd",None)
                    r=bounds(tray)
                    if tray and r.bottom-r.top>15 and r.top>0 and r.top<user.GetSystemMetrics(1)-12:
                        taskbar=automation.ElementFromHandle(tray)
                        start=taskbar.FindFirst(4,start_id)
                        if start:
                            self.layout.emit(r.top,r.bottom-r.top,start.CurrentBoundingRectangle.left)
                        else:
                            self.layout.emit(0,0,0)
                    else:
                        self.layout.emit(0,0,0)
                except Exception:
                    self.layout.emit(0,0,0)
                time.sleep(1.5)
        except Exception:
            logging.exception("Cannot locate Start")
        finally:
            comtypes.CoUninitialize()
