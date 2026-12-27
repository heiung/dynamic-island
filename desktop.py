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
user.GetWindow.argtypes=[W.HWND,W.UINT]
user.GetWindow.restype=W.HWND

def on_top(widget):
    user.SetWindowPos(int(widget.winId()), -1,0,0,0,0,0x13)

def above_tray(widget):
    tray=user.FindWindowW("Shell_TrayWnd",None)
    if not tray:
        return True
    hwnd=int(widget.winId())
    if not hwnd:
        return False
    h=tray
    for _ in range(128):
        h=user.GetWindow(h,3) # GW_HWNDPREV
        if not h:
            return False
        if h==hwnd:
            return True
    return False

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

def taskbar_light():
    """Return True when the Windows 11 taskbar uses a light surface."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            try:
                sys_light, _ = winreg.QueryValueEx(k, "SystemUsesLightTheme")
            except OSError:
                try:
                    sys_light, _ = winreg.QueryValueEx(k, "AppsUseLightTheme")
                except OSError:
                    sys_light = 0
            try:
                color_prev, _ = winreg.QueryValueEx(k, "ColorPrevalence")
            except OSError:
                color_prev = 0
        if int(color_prev) == 1:
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\DWM") as dk:
                    col, _ = winreg.QueryValueEx(dk, "ColorizationColor")
                col = int(col) & 0xFFFFFFFF
                r = (col >> 16) & 0xFF
                g = (col >> 8) & 0xFF
                b = col & 0xFF
                return (0.299 * r + 0.587 * g + 0.114 * b) > 165
            except (OSError, ValueError):
                return False
        return int(sys_light) == 1
    except (OSError, ValueError):
        return False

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
                last_start_left=None
                uia_misses=0
                ticks=0
                while not self.stopping:
                    try:
                        tray=user.FindWindowW("Shell_TrayWnd",None)
                        r=bounds(tray)
                        if tray and r.bottom-r.top>15 and r.top>0 and r.top<user.GetSystemMetrics(1)-12:
                            rect_key=(tray,r.left,r.top,r.right,r.bottom)
                            if rect_key!=last_tray_rect:
                                last_tray_rect=rect_key
                                last_start_left=None
                                uia_misses=0
                            if last_start_left is None or ticks%3==0:
                                taskbar=uia.element_from_handle(tray)
                                start=None
                                try:
                                    if taskbar:
                                        start=taskbar.find_first(4,start_cond)
                                    if start:
                                        last_start_left=start.bounding_rect.left
                                        uia_misses=0
                                    else:
                                        uia_misses+=1
                                        if uia_misses>=3:
                                            last_start_left=None
                                finally:
                                    if start:
                                        start.close()
                                    if taskbar:
                                        taskbar.close()
                            val=(r.top,r.bottom-r.top,last_start_left) if last_start_left is not None else (0,0,0)
                            self.layout.emit(*val)
                        else:
                            last_tray_rect=None
                            last_start_left=None
                            uia_misses=0
                            self.layout.emit(0,0,0)
                    except RuntimeError:
                        break
                    except Exception:
                        uia_misses+=1
                        if last_tray_rect is not None and last_start_left is not None and uia_misses<3:
                            val=(last_tray_rect[2],last_tray_rect[4]-last_tray_rect[2],last_start_left)
                        else:
                            last_tray_rect=None
                            last_start_left=None
                            val=(0,0,0)
                        try:
                            self.layout.emit(*val)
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
