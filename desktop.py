"""Read the taskbar bounds in physical pixels, never modify Explorer."""
import ctypes as C
from ctypes import wintypes as W
import logging
import os
import time
import threading
import wincom
from PySide6.QtCore import QObject,Signal

user=C.windll.user32
user.WindowFromPoint.argtypes=[W.POINT]
user.WindowFromPoint.restype=W.HWND
user.FindWindowW.restype=W.HWND
user.GetWindowRect.argtypes=[W.HWND,C.POINTER(W.RECT)]
user.SetWindowPos.argtypes=[W.HWND,W.HWND,C.c_int,C.c_int,C.c_int,C.c_int,W.UINT]
user.GetClassNameW.argtypes=[W.HWND,W.LPWSTR,C.c_int]
user.GetWindow.argtypes=[W.HWND,W.UINT]
user.GetWindow.restype=W.HWND
user.ShowWindow.argtypes=[W.HWND,C.c_int]
user.IsWindowVisible.argtypes=[W.HWND]
user.IsWindowVisible.restype=W.BOOL
user.GetWindowThreadProcessId.argtypes=[W.HWND,C.POINTER(W.DWORD)]
user.GetWindowThreadProcessId.restype=W.DWORD
user.SetWinEventHook.restype=W.HANDLE
user.SetWinEventHook.argtypes=[W.DWORD,W.DWORD,W.HMODULE,C.c_void_p,W.DWORD,W.DWORD,W.DWORD]
user.UnhookWinEvent.argtypes=[W.HANDLE]

_WINEVENTPROC=C.WINFUNCTYPE(None,W.HANDLE,W.DWORD,W.HWND,W.LONG,W.LONG,W.DWORD,W.DWORD)

def restore_without_focus(widget):
    # Qt showNormal() may activate a minimized tool window despite WA_ShowWithoutActivating.
    user.ShowWindow(int(widget.winId()),4)  # SW_SHOWNOACTIVATE

def on_top(widget):
    # Keep keyboard focus in Search (or the current app). Also repair a native
    # hide that hasn't changed Qt's visibility state.
    hwnd=int(widget.winId())
    flags=0x0213  # NOSIZE | NOMOVE | NOACTIVATE | NOOWNERZORDER
    if widget.isVisible() and not user.IsWindowVisible(hwnd):
        flags|=0x0040  # SHOWWINDOW
    user.SetWindowPos(hwnd,-1,0,0,0,0,flags)

def above_tray(widget):
    tray=user.FindWindowW("Shell_TrayWnd",None)
    if not tray:
        return True
    hwnd=int(widget.winId())
    if not hwnd:
        return False
    # Start at the front. In fullscreen Explorer can move the taskbar behind
    # hundreds of windows, well beyond a bounded walk up from the taskbar.
    h=user.GetWindow(hwnd,0)  # GW_HWNDFIRST
    for _ in range(128):
        if h==hwnd:
            return True
        if h==tray:
            return False
        if not h:
            break
        h=user.GetWindow(h,2)  # GW_HWNDNEXT
    # If a window disappeared during enumeration, rely on the hit test.
    return True

def bounds(hwnd):
    r=W.RECT()
    user.GetWindowRect(hwnd,C.byref(r))
    return r

def covered(widget):
    """Detect a flyout above the Island even if Explorer's tray stays below it."""
    hwnd=int(widget.winId())
    if not user.IsWindowVisible(hwnd):
        return True
    r=bounds(hwnd)
    # Use physical coordinates, including negative coordinates on other displays.
    point=W.POINT((r.left+r.right)//2,(r.top+r.bottom)//2)
    hit=user.WindowFromPoint(point)
    if not hit or hit==hwnd:
        return False
    pid=W.DWORD()
    user.GetWindowThreadProcessId(hit,C.byref(pid))
    return bool(pid.value and pid.value!=os.getpid())

class TrayWatch:
    """Out-of-context WinEvent hooks for instant Z-order recovery on app switches."""
    def __init__(self, callback):
        self.callback=callback
        self._cb=_WINEVENTPROC(self._dispatch)
        self._global_hooks=[]
        self._tray_hooks=[]
        self._tray_key=None

    def _dispatch(self, hook, ev, hwnd, id_obj, id_child, tid, ms):
        if id_obj!=0: # OBJID_WINDOW only
            return
        try:
            self.callback(int(ev))
        except Exception:
            pass

    def start(self):
        if self._global_hooks:
            self.refresh_tray()
            return
        flags=0x0002 # WINEVENT_OUTOFCONTEXT | WINEVENT_SKIPOWNPROCESS
        for ev_min, ev_max in ((0x0003,0x0003),(0x0014,0x0015),(0x0016,0x0017)):
            h=user.SetWinEventHook(ev_min,ev_max,None,self._cb,0,0,flags)
            if h:
                self._global_hooks.append(h)
        self.refresh_tray()

    def _unhook(self, handles):
        for h in handles:
            try:
                user.UnhookWinEvent(h)
            except Exception:
                pass
        handles.clear()

    def refresh_tray(self):
        tray=user.FindWindowW("Shell_TrayWnd",None)
        if not tray:
            if self._tray_hooks:
                self._unhook(self._tray_hooks)
                self._tray_key=None
            return
        pid=W.DWORD()
        tid=user.GetWindowThreadProcessId(tray,C.byref(pid))
        key=(int(pid.value),int(tid))
        if key==self._tray_key and self._tray_hooks:
            return
        self._unhook(self._tray_hooks)
        self._tray_key=key
        flags=0x0002
        for ev in (0x8004,0x800B):
            h=user.SetWinEventHook(ev,ev,None,self._cb,pid.value,tid,flags)
            if h:
                self._tray_hooks.append(h)

    def stop(self):
        self._unhook(self._tray_hooks)
        self._unhook(self._global_hooks)
        self._tray_key=None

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
