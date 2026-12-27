"""Read local devices on a COM worker. Only explicit user actions change settings."""
import ctypes as C
from ctypes import wintypes as W
import queue
import threading
import time
import re
import logging
import comtypes.client as cc
import comtypes
from pycaw.pycaw import AudioUtilities as Audio
from pycaw.constants import EDataFlow,DEVICE_STATE,ERole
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
    _fields_=[("fmtid",comtypes.GUID),("pid",W.DWORD)]

def bt_levels():
    """Match Bluetooth child nodes with their parent's name, never guess a level."""
    cm=C.windll.cfgmgr32
    size=W.ULONG()
    if cm.CM_Get_Device_ID_List_SizeW(C.byref(size),None,0x100):
        return {}
    buf=C.create_unicode_buffer(size.value)
    if cm.CM_Get_Device_ID_ListW(None,buf,size.value,0x100):
        return {}
    key=Key(comtypes.GUID("{104EA319-6EE2-4701-BD47-8DDBF425BBE5}"),2)
    def prop(node,k):
        data=C.create_string_buffer(2048)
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
        value=prop(node,key)
        if not isinstance(value,int) or not 0<=value<=100:
            continue
        for _ in range(3):
            for pid in (14,2):
                name=prop(node,Key(comtypes.GUID("{A45C254E-DF1C-4EFD-8020-67D146A850E0}"),pid))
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

def microphone():
    mic=Audio.GetMicrophone()
    if not hasattr(mic,"EndpointVolume"):
        mic=Audio.CreateDevice(mic)
    return mic.EndpointVolume

def endpoints():
    return {d.id:d.FriendlyName for d in Audio.GetAllDevices(EDataFlow.eRender.value,DEVICE_STATE.ACTIVE.value)}

def switch(device):
    if device not in endpoints():
        raise ValueError("Disconnected")
    try:
        Audio.SetDefaultDevice(device,[ERole.eConsole,ERole.eMultimedia])
    except OSError as exc:
        # Some comtypes versions return None for a successful HRESULT.
        if "HRESULT None" not in str(exc):
            raise
        try:
            Audio.SetDefaultDevice(device,[ERole.eMultimedia])
        except OSError as other:
            if "HRESULT None" not in str(other):
                raise
    if Audio.GetSpeakers().id!=device:
        raise OSError("Not selected")

def display(write=None):
    svc=cc.CreateObject("WbemScripting.SWbemLocator",dynamic=True).ConnectServer(".","root\\wmi")
    for screen in svc.ExecQuery("SELECT * FROM WmiMonitorBrightness"):
        if not screen.Properties_.Item("Active").Value:
            continue
        if write is None:
            return int(screen.Properties_.Item("CurrentBrightness").Value)
        for target in svc.ExecQuery("SELECT * FROM WmiMonitorBrightnessMethods"):
            if target.Properties_.Item("InstanceName").Value!=screen.Properties_.Item("InstanceName").Value:
                continue
            args=target.Methods_.Item("WmiSetBrightness").InParameters.SpawnInstance_()
            args.Properties_.Item("Timeout").Value=0
            requested=max(1,min(100,int(write)))
            args.Properties_.Item("Brightness").Value=requested
            result=target.ExecMethod_("WmiSetBrightness",args)
            if result and result.Properties_.Item("ReturnValue").Value:
                raise OSError("Screen rejected brightness")
            actual=display()
            if actual!=requested:
                time.sleep(.14)
                actual=display()
            if actual!=requested:
                raise OSError("Brightness read-back mismatch")
            return actual
    if write is not None:
        raise OSError("No active WMI brightness control")
    return None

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

    def start(self):
        threading.Thread(target=self.worker,daemon=True).start()

    def request(self,action,value=None):
        self.requests.put((action,value))

    def worker(self):
        comtypes.CoInitializeEx(0)
        try:
            next_level=next_screen=0
            lights=None
            levels={}
            last_devices=None
            action=None
            while not self.done:
                try:
                    if action=="screen":
                        lights=display(value)
                    elif action=="output":
                        switch(value)
                    elif action=="mic":
                        mic=microphone()
                        mic.SetMute(int(value),None)
                        if bool(mic.GetMute())!=value:
                            raise OSError("Microphone read-back mismatch")
                except Exception:
                    logging.exception("Hardware command failed (%s)",action)
                    self.problem.emit({"output":"Không đổi được thiết bị","mic":"Không đổi được micro"}.get(action,"Không chỉnh được độ sáng"))
                t=time.monotonic()
                devices=read(endpoints)
                if t>=next_level or devices!=last_devices:
                    levels=read(bt_levels,{})
                    next_level=t+55
                    last_devices=devices
                if t>=next_screen or action in ("refresh","screen"):
                    lights=read(display)
                    next_screen=t+25
                self.updated.emit(dict(outputs=devices,default=read(lambda: Audio.GetSpeakers().id),
                    levels=levels,mute=read(lambda:bool(microphone().GetMute())),brightness=lights,power=power()))
                try:
                    action,value=self.requests.get(timeout=2)
                except queue.Empty:
                    action=None
        finally:
            comtypes.CoUninitialize()
