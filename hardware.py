"""Read local devices on a COM worker. Only explicit user actions change settings."""
import ctypes as C
from ctypes import wintypes as W
import queue
import threading
import time
import re
import logging
import wincom
from PySide6.QtCore import QObject,Signal

class Power(C.Structure):
    _fields_=[("ac",W.BYTE),("flag",W.BYTE),("level",W.BYTE),("saving",W.BYTE),
              ("left",W.DWORD),("full",W.DWORD)]

def power():
    st=Power()
    if C.windll.kernel32.GetSystemPowerStatus(C.byref(st)) and st.level<=100 and not st.flag&128:
        return int(st.level),st.ac==1
    return None,False

class Key(C.Structure):
    _fields_=[("fmtid",wincom.GUID),("pid",W.DWORD)]

_BT_BATTERY_KEY=Key(wincom.GUID("{104EA319-6EE2-4701-BD47-8DDBF425BBE5}"),2)
_NAME_KEYS=(
    Key(wincom.GUID("{A45C254E-DF1C-4EFD-8020-67D146A850E0}"),14),
    Key(wincom.GUID("{A45C254E-DF1C-4EFD-8020-67D146A850E0}"),2),
)

def bt_levels():
    """Match Bluetooth child nodes with their parent's name, never guess a level."""
    cm=C.windll.cfgmgr32
    size=W.ULONG()
    if cm.CM_Get_Device_ID_List_SizeW(C.byref(size),None,0x100):
        return {}
    buf=C.create_unicode_buffer(size.value)
    if cm.CM_Get_Device_ID_ListW(None,buf,size.value,0x100):
        return {}
    data=C.create_string_buffer(2048)
    def prop(node,k):
        n=W.ULONG(len(data))
        typ=W.ULONG()
        if cm.CM_Get_DevNode_PropertyW(node,C.byref(k),C.byref(typ),data,C.byref(n),0):
            return None
        if typ.value==3:
            return data.raw[0]
        if typ.value==18:
            return C.wstring_at(data)
    found={}
    for device in buf[:].split("\0"):
        if not device.upper().startswith(("BTH","SWD\\MMDEVAPI")):
            continue
        node=W.ULONG()
        if cm.CM_Locate_DevNodeW(C.byref(node),device,0):
            continue
        value=prop(node,_BT_BATTERY_KEY)
        if not isinstance(value,int) or not 0<=value<=100:
            continue
        for _ in range(3):
            for k in _NAME_KEYS:
                name=prop(node,k)
                if isinstance(name,str) and len(name)>2 and not any(
                        hint in name.casefold() for hint in ("enumerator","adapter","bluetooth le device")):
                    found[name]=value
            parent=W.ULONG()
            if cm.CM_Get_Parent(C.byref(parent),node,0):
                break
            node=parent
    return found

def battery_for(name,levels):
    def clean(value):
        return re.sub(r"[\W_]+","",value.casefold())
    target=clean(name)
    for item,battery in sorted(levels.items(),key=lambda pair:-len(pair[0])):
        part=clean(item)
        if part and part not in ("headphones","headset","audio","bluetooth") and part in target:
            return battery

class _Device:
    __slots__=("id",)
    def __init__(self,dev_id):
        self.id=dev_id

class Audio:
    @staticmethod
    def GetSpeakers():
        with wincom.coinit():
            enum=wincom.AudioEnumerator()
            try:
                return _Device(enum.default_device_id(0,0))
            finally:
                enum.close()

def microphone(enum=None):
    if enum is not None:
        return enum.default_volume(1,0)
    with wincom.coinit():
        own=wincom.AudioEnumerator()
        try:
            return own.default_volume(1,0)
        finally:
            own.close()

def endpoints(enum=None):
    if enum is not None:
        return enum.render_endpoints()
    with wincom.coinit():
        own=wincom.AudioEnumerator()
        try:
            return own.render_endpoints()
        finally:
            own.close()

def switch(device,enum=None):
    if device not in endpoints(enum):
        raise ValueError("Disconnected")
    wincom.set_default_endpoint(device)
    current=enum.default_device_id(0,0) if enum is not None else Audio.GetSpeakers().id
    if current!=device:
        raise OSError("Not selected")

def display(write=None):
    with wincom.coinit():
        return wincom.wmi_brightness(write)

def read(fn,default=None):
    try:
        return fn()
    except Exception:
        return default

class Hardware(QObject):
    updated=Signal(dict)
    problem=Signal(str)

    def __init__(self):
        super().__init__()
        self.requests=queue.Queue()
        self.done=False
        self.want_brightness=lambda: True
        self.panel_visible=lambda: False

    def start(self):
        threading.Thread(target=self.worker,daemon=True).start()

    def request(self,action,value=None):
        self.requests.put((action,value))

    def worker(self):
        with wincom.coinit():
            enum=None
            try:
                next_level=next_screen=0
                lights=None
                levels={}
                last_devices=None
                last_payload=None
                action=None
                while not self.done:
                    if enum is None:
                        enum=read(wincom.AudioEnumerator)
                    try:
                        if action=="screen":
                            lights=display(value)
                            next_screen=time.monotonic()+30
                        elif action=="output":
                            switch(value,enum)
                        elif action=="mic":
                            mic=microphone(enum)
                            try:
                                mic.SetMute(int(value),None)
                                if bool(mic.GetMute())!=value:
                                    raise OSError("Microphone read-back mismatch")
                            finally:
                                mic.close()
                    except Exception:
                        logging.exception("Hardware command failed (%s)",action)
                        try:
                            self.problem.emit({"output":"Không đổi được thiết bị","mic":"Không đổi được micro"}.get(action,"Không chỉnh được độ sáng"))
                        except RuntimeError:
                            break
                    t=time.monotonic()
                    devices=read(lambda: endpoints(enum)) if enum is not None else None
                    if devices is None and enum is not None:
                        enum.close()
                        enum=None
                    if t>=next_level or devices!=last_devices:
                        levels=read(bt_levels,{})
                        next_level=t+120
                        last_devices=devices
                    if action in ("refresh","screen") or (self.want_brightness() and (lights is None or (self.panel_visible() and t>=next_screen))):
                        if action!="screen":
                            lights=read(display)
                            next_screen=t+30
                    def _read_mute():
                        if enum is None:
                            return None
                        m=microphone(enum)
                        try:
                            return bool(m.GetMute())
                        finally:
                            m.close()
                    payload=dict(
                        outputs=devices,
                        default=read(lambda: enum.default_device_id(0,0)) if enum is not None else None,
                        levels=levels,
                        mute=read(_read_mute),
                        brightness=lights,
                        power=power(),
                    )
                    if payload!=last_payload or action is not None:
                        last_payload=payload
                        try:
                            self.updated.emit(payload)
                        except RuntimeError:
                            break
                    timeout=2.0 if self.panel_visible() else 5.0
                    try:
                        action,value=self.requests.get(timeout=timeout)
                    except queue.Empty:
                        action=None
            finally:
                if enum is not None:
                    enum.close()
