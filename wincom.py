"""Lightweight pure-ctypes COM wrappers for UIAutomation, Core Audio, and WMI."""
import ctypes
from ctypes import (
    POINTER,
    byref,
    c_float,
    c_int,
    c_long,
    c_longlong,
    c_size_t,
    c_ubyte,
    c_uint,
    c_ulong,
    c_ushort,
    c_void_p,
    c_wchar_p,
    cast,
    create_unicode_buffer,
    windll,
    wintypes as W,
)
from contextlib import contextmanager
import gc
import time

ole32 = windll.ole32
oleaut32 = windll.oleaut32
k32 = windll.kernel32


class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", c_ulong),
        ("Data2", c_ushort),
        ("Data3", c_ushort),
        ("Data4", c_ubyte * 8),
    ]

    def __init__(self, text=None):
        super().__init__()
        if text:
            hr = ole32.CLSIDFromString(text, byref(self))
            if hr != 0:
                raise OSError(hr, f"Invalid GUID: {text}")

    @classmethod
    def from_str(cls, text):
        return cls(text)

    def __bytes__(self):
        return bytes(self)

    def __eq__(self, other):
        return isinstance(other, GUID) and bytes(self) == bytes(other)

    def __hash__(self):
        return hash(bytes(self))


class PROPERTYKEY(ctypes.Structure):
    _fields_ = [("fmtid", GUID), ("pid", W.DWORD)]


class VARIANT(ctypes.Structure):
    _fields_ = [
        ("vt", c_ushort),
        ("r1", c_ushort),
        ("r2", c_ushort),
        ("r3", c_ushort),
        ("val", c_longlong),
        ("pad", c_longlong),
    ]


class PROPVARIANT(ctypes.Structure):
    _fields_ = [
        ("vt", c_ushort),
        ("r1", c_ushort),
        ("r2", c_ushort),
        ("r3", c_ushort),
        ("val", c_longlong),
        ("pad", c_longlong),
    ]


ole32.CoInitializeEx.argtypes = [c_void_p, W.DWORD]
ole32.CoInitializeEx.restype = c_long
ole32.CoUninitialize.argtypes = []
ole32.CoUninitialize.restype = None
ole32.CLSIDFromString.argtypes = [c_wchar_p, POINTER(GUID)]
ole32.CLSIDFromString.restype = c_long
ole32.CoCreateInstance.argtypes = [POINTER(GUID), c_void_p, W.DWORD, POINTER(GUID), POINTER(c_void_p)]
ole32.CoCreateInstance.restype = c_long
ole32.CoTaskMemFree.argtypes = [c_void_p]
ole32.CoTaskMemFree.restype = None
ole32.PropVariantClear.argtypes = [c_void_p]
ole32.PropVariantClear.restype = c_long
ole32.CoSetProxyBlanket.argtypes = [c_void_p, W.DWORD, W.DWORD, c_wchar_p, W.DWORD, W.DWORD, c_void_p, W.DWORD]
ole32.CoSetProxyBlanket.restype = c_long

oleaut32.SysAllocString.argtypes = [c_wchar_p]
oleaut32.SysAllocString.restype = c_void_p
oleaut32.SysFreeString.argtypes = [c_void_p]
oleaut32.SysFreeString.restype = None
oleaut32.VariantClear.argtypes = [c_void_p]
oleaut32.VariantClear.restype = c_long

k32.OpenProcess.argtypes = [W.DWORD, W.BOOL, W.DWORD]
k32.OpenProcess.restype = W.HANDLE
k32.QueryFullProcessImageNameW.argtypes = [W.HANDLE, W.DWORD, W.LPWSTR, POINTER(W.DWORD)]
k32.QueryFullProcessImageNameW.restype = W.BOOL
k32.CloseHandle.argtypes = [W.HANDLE]
k32.CloseHandle.restype = W.BOOL
k32.GetCurrentProcess.argtypes = []
k32.GetCurrentProcess.restype = W.HANDLE
k32.SetProcessWorkingSetSize.argtypes = [W.HANDLE, c_size_t, c_size_t]
k32.SetProcessWorkingSetSize.restype = W.BOOL

_PROTO = {}
_VTBL_PTR = POINTER(POINTER(c_void_p))


def vcall(ptr, index, restype, *argtypes):
    key = (restype, argtypes)
    proto = _PROTO.get(key)
    if proto is None:
        proto = ctypes.WINFUNCTYPE(restype, c_void_p, *argtypes)
        _PROTO[key] = proto
    vtbl = cast(ptr, _VTBL_PTR).contents
    return proto(vtbl[index])


def release(ptr):
    if ptr is None:
        return
    if isinstance(ptr, c_void_p):
        addr = ptr.value
        if addr:
            ptr.value = None
            vcall(addr, 2, c_ulong)(addr)
    elif ptr:
        vcall(ptr, 2, c_ulong)(ptr)


def _check_hr(hr, label="COM call"):
    if hr < 0:
        raise OSError(hr, f"{label} failed (0x{hr & 0xFFFFFFFF:08X})")


def _create(clsid, iid, ctx=23):
    out = c_void_p()
    hr = ole32.CoCreateInstance(byref(clsid), None, ctx, byref(iid), byref(out))
    _check_hr(hr, "CoCreateInstance")
    return out


@contextmanager
def coinit(flags=0):
    hr = ole32.CoInitializeEx(None, flags)
    uninit = hr in (0, 1)  # S_OK or S_FALSE; RPC_E_CHANGED_MODE (-2147417850) must not uninit
    if not uninit and hr != -2147417850:
        _check_hr(hr, "CoInitializeEx")
    try:
        yield
    finally:
        if uninit:
            ole32.CoUninitialize()


def proc_name(pid):
    if not pid:
        return ""
    handle = k32.OpenProcess(0x1000, False, pid)
    if not handle:
        return ""
    try:
        buf = create_unicode_buffer(260)
        size = W.DWORD(260)
        if k32.QueryFullProcessImageNameW(handle, 0, buf, byref(size)):
            return buf.value.rsplit("\\", 1)[-1]
        return ""
    finally:
        k32.CloseHandle(handle)


def trim_memory():
    gc.collect()
    try:
        k32.SetProcessWorkingSetSize(k32.GetCurrentProcess(), c_size_t(-1), c_size_t(-1))
    except Exception:
        pass


# --- UIAutomation ---
_CLSID_CUIAutomation = GUID.from_str("{FF48DBA4-60EF-4201-AA87-54103EEF594E}")
_IID_IUIAutomation = GUID.from_str("{30CBE57D-D9D0-452A-AB13-7AC5AC4825EE}")


class UIElement:
    __slots__ = ("_ptr",)

    def __init__(self, ptr):
        self._ptr = ptr

    def __bool__(self):
        return bool(self._ptr and self._ptr.value)

    def set_focus(self):
        if self._ptr and self._ptr.value:
            _check_hr(vcall(self._ptr, 3, c_long)(self._ptr), "SetFocus")

    def find_first(self, scope, cond):
        out = c_void_p()
        hr = vcall(self._ptr, 5, c_long, c_int, c_void_p, POINTER(c_void_p))(self._ptr, scope, cond, byref(out))
        if hr < 0 or not out.value:
            return None
        return UIElement(out)

    def find_all(self, scope, cond, limit=16):
        arr = c_void_p()
        hr = vcall(self._ptr, 6, c_long, c_int, c_void_p, POINTER(c_void_p))(self._ptr, scope, cond, byref(arr))
        if hr < 0 or not arr.value:
            return []
        try:
            length = c_int()
            if vcall(arr, 3, c_long, POINTER(c_int))(arr, byref(length)) < 0:
                return []
            items = []
            count = min(limit, max(0, length.value))
            get_el = vcall(arr, 4, c_long, c_int, POINTER(c_void_p))
            for i in range(count):
                el = c_void_p()
                if get_el(arr, i, byref(el)) >= 0 and el.value:
                    items.append(UIElement(el))
            return items
        finally:
            release(arr)

    @property
    def name(self):
        bstr = c_void_p()
        if vcall(self._ptr, 23, c_long, POINTER(c_void_p))(self._ptr, byref(bstr)) < 0 or not bstr.value:
            return ""
        try:
            return ctypes.wstring_at(bstr.value)
        finally:
            oleaut32.SysFreeString(bstr)

    @property
    def is_enabled(self):
        flag = W.BOOL()
        if vcall(self._ptr, 28, c_long, POINTER(W.BOOL))(self._ptr, byref(flag)) < 0:
            return False
        return bool(flag.value)

    @property
    def is_password(self):
        flag = W.BOOL()
        if vcall(self._ptr, 35, c_long, POINTER(W.BOOL))(self._ptr, byref(flag)) < 0:
            return False
        return bool(flag.value)

    @property
    def is_offscreen(self):
        flag = W.BOOL()
        if vcall(self._ptr, 38, c_long, POINTER(W.BOOL))(self._ptr, byref(flag)) < 0:
            return False
        return bool(flag.value)

    @property
    def bounding_rect(self):
        rc = W.RECT()
        _check_hr(vcall(self._ptr, 43, c_long, POINTER(W.RECT))(self._ptr, byref(rc)), "BoundingRectangle")
        return rc

    def close(self):
        ptr = self._ptr
        self._ptr = None
        release(ptr)

    def __del__(self):
        try:
            self.close()
        except Exception:
            pass


class UIAutomation:
    __slots__ = ("_ptr",)

    def __init__(self):
        self._ptr = _create(_CLSID_CUIAutomation, _IID_IUIAutomation, ctx=1)

    def element_from_handle(self, hwnd):
        if not hwnd:
            return None
        out = c_void_p()
        hr = vcall(self._ptr, 6, c_long, W.HWND, POINTER(c_void_p))(self._ptr, hwnd, byref(out))
        if hr < 0 or not out.value:
            return None
        return UIElement(out)

    def prop_condition(self, prop_id, value):
        out = c_void_p()
        bstr = None
        try:
            if isinstance(value, str):
                bstr = oleaut32.SysAllocString(value)
                var = VARIANT(8, 0, 0, 0, bstr, 0)
            else:
                var = VARIANT(3, 0, 0, 0, int(value), 0)
            hr = vcall(self._ptr, 23, c_long, c_int, VARIANT, POINTER(c_void_p))(
                self._ptr, prop_id, var, byref(out)
            )
            _check_hr(hr, "CreatePropertyCondition")
            return out
        finally:
            if bstr:
                oleaut32.SysFreeString(bstr)

    def or_condition(self, cond1, cond2):
        out = c_void_p()
        hr = vcall(self._ptr, 28, c_long, c_void_p, c_void_p, POINTER(c_void_p))(
            self._ptr, cond1, cond2, byref(out)
        )
        _check_hr(hr, "CreateOrCondition")
        return out

    def close(self):
        ptr = self._ptr
        self._ptr = None
        release(ptr)

    def __del__(self):
        try:
            self.close()
        except Exception:
            pass


# --- Core Audio ---
_CLSID_MMDeviceEnumerator = GUID.from_str("{BCDE0395-E52F-467C-8E3D-C4579291692E}")
_IID_IMMDeviceEnumerator = GUID.from_str("{A95664D2-9614-4F35-A746-DE8DB63617E6}")
_IID_IAudioEndpointVolume = GUID.from_str("{5CDF2C82-841E-4546-9722-0CF74078229A}")
_IID_IAudioMeterInformation = GUID.from_str("{C02216F6-8C67-4B5B-9D00-D008E73E0064}")
_CLSID_PolicyConfig = GUID.from_str("{870AF99C-171D-4F9E-AF0D-E63DF40C2BC9}")
_IID_IPolicyConfig = GUID.from_str("{F8679F50-850A-41CF-9C72-430F290290C8}")
_IID_IAudioSessionManager2 = GUID.from_str("{77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F}")
_IID_IAudioSessionControl2 = GUID.from_str("{BFB7FF88-7239-4FC9-8FA2-07C950BE9C6D}")
_IID_ISimpleAudioVolume = GUID.from_str("{87CE5498-68D6-44E5-9215-6DA47EF883D8}")
_PKEY_FriendlyName = PROPERTYKEY(GUID.from_str("{A45C254E-DF1C-4EFD-8020-67D146A850E0}"), 14)


class EndpointVolume:
    __slots__ = ("_ptr",)

    def __init__(self, ptr):
        self._ptr = ptr

    def GetMasterVolumeLevelScalar(self):
        val = c_float()
        _check_hr(vcall(self._ptr, 9, c_long, POINTER(c_float))(self._ptr, byref(val)), "GetMasterVolumeLevelScalar")
        return float(val.value)

    def SetMasterVolumeLevelScalar(self, value, ctx=None):
        _check_hr(vcall(self._ptr, 7, c_long, c_float, c_void_p)(self._ptr, float(value), ctx), "SetMasterVolumeLevelScalar")

    def GetMute(self):
        val = W.BOOL()
        _check_hr(vcall(self._ptr, 15, c_long, POINTER(W.BOOL))(self._ptr, byref(val)), "GetMute")
        return bool(val.value)

    def SetMute(self, value, ctx=None):
        _check_hr(vcall(self._ptr, 14, c_long, W.BOOL, c_void_p)(self._ptr, int(bool(value)), ctx), "SetMute")

    def close(self):
        ptr = self._ptr
        self._ptr = None
        release(ptr)

    def __del__(self):
        try:
            self.close()
        except Exception:
            pass


class PeakMeter:
    __slots__ = ("_ptr",)

    def __init__(self, ptr):
        self._ptr = ptr

    def GetPeakValue(self):
        val = c_float()
        _check_hr(vcall(self._ptr, 3, c_long, POINTER(c_float))(self._ptr, byref(val)), "GetPeakValue")
        return float(val.value)

    def close(self):
        ptr = self._ptr
        self._ptr = None
        release(ptr)

    def __del__(self):
        try:
            self.close()
        except Exception:
            pass


class SimpleAudioVolume:
    __slots__ = ("_ptr",)

    def __init__(self, ptr):
        self._ptr = ptr

    def SetMasterVolume(self, value, ctx=None):
        _check_hr(vcall(self._ptr, 3, c_long, c_float, c_void_p)(self._ptr, float(value), ctx), "SetMasterVolume")

    def GetMasterVolume(self):
        val = c_float()
        _check_hr(vcall(self._ptr, 4, c_long, POINTER(c_float))(self._ptr, byref(val)), "GetMasterVolume")
        return float(val.value)

    def close(self):
        ptr = self._ptr
        self._ptr = None
        release(ptr)

    def __del__(self):
        try:
            self.close()
        except Exception:
            pass


class AudioEnumerator:
    __slots__ = ("_ptr",)

    def __init__(self):
        self._ptr = _create(_CLSID_MMDeviceEnumerator, _IID_IMMDeviceEnumerator, ctx=23)

    def _default_endpoint(self, flow=0, role=0):
        dev = c_void_p()
        hr = vcall(self._ptr, 4, c_long, c_int, c_int, POINTER(c_void_p))(self._ptr, flow, role, byref(dev))
        _check_hr(hr, "GetDefaultAudioEndpoint")
        return dev

    def _activate(self, dev, iid):
        out = c_void_p()
        hr = vcall(dev, 3, c_long, POINTER(GUID), c_ulong, c_void_p, POINTER(c_void_p))(
            dev, byref(iid), 23, None, byref(out)
        )
        _check_hr(hr, "IMMDevice::Activate")
        return out

    def default_device_id(self, flow=0, role=0):
        dev = self._default_endpoint(flow, role)
        idp = c_void_p()
        try:
            hr = vcall(dev, 5, c_long, POINTER(c_void_p))(dev, byref(idp))
            _check_hr(hr, "GetId")
            return ctypes.wstring_at(idp.value) if idp.value else ""
        finally:
            if idp.value:
                ole32.CoTaskMemFree(idp)
            release(dev)

    def default_volume(self, flow=0, role=0):
        dev = self._default_endpoint(flow, role)
        try:
            return EndpointVolume(self._activate(dev, _IID_IAudioEndpointVolume))
        finally:
            release(dev)

    def default_meter(self, flow=0, role=0):
        dev = self._default_endpoint(flow, role)
        try:
            return PeakMeter(self._activate(dev, _IID_IAudioMeterInformation))
        finally:
            release(dev)

    def default_speaker_and_meter(self):
        dev = self._default_endpoint(0, 0)
        try:
            vol = EndpointVolume(self._activate(dev, _IID_IAudioEndpointVolume))
            meter = PeakMeter(self._activate(dev, _IID_IAudioMeterInformation))
            return vol, meter
        finally:
            release(dev)

    def render_endpoints(self):
        coll = c_void_p()
        hr = vcall(self._ptr, 3, c_long, c_int, W.DWORD, POINTER(c_void_p))(self._ptr, 0, 1, byref(coll))
        _check_hr(hr, "EnumAudioEndpoints")
        result = {}
        try:
            count = c_uint()
            _check_hr(vcall(coll, 3, c_long, POINTER(c_uint))(coll, byref(count)), "GetCount")
            get_item = vcall(coll, 4, c_long, c_uint, POINTER(c_void_p))
            for i in range(count.value):
                dev = c_void_p()
                if get_item(coll, i, byref(dev)) < 0 or not dev.value:
                    continue
                idp = c_void_p()
                store = c_void_p()
                pv = PROPVARIANT()
                try:
                    if vcall(dev, 5, c_long, POINTER(c_void_p))(dev, byref(idp)) < 0 or not idp.value:
                        continue
                    dev_id = ctypes.wstring_at(idp.value)
                    name = dev_id
                    if vcall(dev, 4, c_long, W.DWORD, POINTER(c_void_p))(dev, 0, byref(store)) >= 0 and store.value:
                        if vcall(store, 5, c_long, POINTER(PROPERTYKEY), POINTER(PROPVARIANT))(
                            store, byref(_PKEY_FriendlyName), byref(pv)
                        ) >= 0 and pv.vt == 31 and pv.val:
                            name = ctypes.wstring_at(pv.val)
                    result[dev_id] = name
                finally:
                    ole32.PropVariantClear(byref(pv))
                    if idp.value:
                        ole32.CoTaskMemFree(idp)
                    release(store)
                    release(dev)
            return result
        finally:
            release(coll)

    def audio_sessions(self):
        dev = self._default_endpoint(0, 0)
        mgr = c_void_p()
        senum = c_void_p()
        items = []
        try:
            mgr = self._activate(dev, _IID_IAudioSessionManager2)
            _check_hr(vcall(mgr, 5, c_long, POINTER(c_void_p))(mgr, byref(senum)), "GetSessionEnumerator")
            count = c_int()
            _check_hr(vcall(senum, 3, c_long, POINTER(c_int))(senum, byref(count)), "SessionGetCount")
            get_session = vcall(senum, 4, c_long, c_int, POINTER(c_void_p))
            for i in range(max(0, count.value)):
                ctl = c_void_p()
                ctl2 = c_void_p()
                vol = c_void_p()
                try:
                    if get_session(senum, i, byref(ctl)) < 0 or not ctl.value:
                        continue
                    qi = vcall(ctl, 0, c_long, POINTER(GUID), POINTER(c_void_p))
                    if qi(ctl, byref(_IID_IAudioSessionControl2), byref(ctl2)) < 0 or not ctl2.value:
                        continue
                    pid = W.DWORD()
                    if vcall(ctl2, 14, c_long, POINTER(W.DWORD))(ctl2, byref(pid)) < 0 or not pid.value:
                        continue
                    name = proc_name(pid.value)
                    if not name:
                        continue
                    if qi(ctl, byref(_IID_ISimpleAudioVolume), byref(vol)) >= 0 and vol.value:
                        items.append((name, SimpleAudioVolume(vol)))
                        vol = c_void_p()  # Ownership transferred to SimpleAudioVolume
                finally:
                    release(vol)
                    release(ctl2)
                    release(ctl)
            return items
        finally:
            release(senum)
            release(mgr)
            release(dev)

    def close(self):
        ptr = self._ptr
        self._ptr = None
        release(ptr)

    def __del__(self):
        try:
            self.close()
        except Exception:
            pass


def set_default_endpoint(device_id):
    pc = _create(_CLSID_PolicyConfig, _IID_IPolicyConfig, ctx=23)
    try:
        fn = vcall(pc, 13, c_long, c_wchar_p, c_int)
        hr0 = fn(pc, device_id, 0)  # eConsole
        hr1 = fn(pc, device_id, 1)  # eMultimedia
        if hr0 < 0 and hr1 < 0:
            _check_hr(hr0, "SetDefaultEndpoint")
    finally:
        release(pc)


# --- WMI Brightness ---
_CLSID_WbemLocator = GUID.from_str("{4590F811-1D3A-11D0-891F-00AA004B2E24}")
_IID_IWbemLocator = GUID.from_str("{DC12A687-737F-11CF-884D-00AA004B2E24}")


def _wmi_get(obj, prop_name):
    var = VARIANT()
    hr = vcall(obj, 4, c_long, c_wchar_p, c_long, POINTER(VARIANT), c_void_p, c_void_p)(
        obj, prop_name, 0, byref(var), None, None
    )
    if hr < 0:
        oleaut32.VariantClear(byref(var))
        return None
    try:
        vt = var.vt
        if vt == 17:  # VT_UI1
            return int(var.val & 0xFF)
        if vt == 11:  # VT_BOOL
            return bool(var.val & 0xFFFF)
        if vt in (2, 3, 18, 19):  # VT_I2, VT_I4, VT_UI2, VT_UI4
            return int(var.val & 0xFFFFFFFF)
        if vt == 8 and var.val:  # VT_BSTR
            return ctypes.wstring_at(var.val)
        return None
    finally:
        oleaut32.VariantClear(byref(var))


def _wmi_connect():
    loc = _create(_CLSID_WbemLocator, _IID_IWbemLocator, ctx=1)
    svc = c_void_p()
    bns = oleaut32.SysAllocString("root\\wmi")
    try:
        hr = vcall(
            loc, 3, c_long, c_void_p, c_void_p, c_void_p, c_void_p, c_long, c_void_p, c_void_p, POINTER(c_void_p)
        )(loc, bns, None, None, None, 0, None, None, byref(svc))
        _check_hr(hr, "IWbemLocator::ConnectServer")
        ole32.CoSetProxyBlanket(svc, 10, 0, None, 3, 3, None, 0)
        return svc
    except Exception:
        release(svc)
        raise
    finally:
        oleaut32.SysFreeString(bns)
        release(loc)


def _wmi_query(svc, wql):
    bwql = oleaut32.SysAllocString("WQL")
    bq = oleaut32.SysAllocString(wql)
    en = c_void_p()
    try:
        hr = vcall(svc, 20, c_long, c_void_p, c_void_p, c_long, c_void_p, POINTER(c_void_p))(
            svc, bwql, bq, 0x30, None, byref(en)
        )
        _check_hr(hr, "ExecQuery")
        return en
    finally:
        oleaut32.SysFreeString(bq)
        oleaut32.SysFreeString(bwql)


def _wmi_read_active(svc):
    en = _wmi_query(svc, "SELECT Active,CurrentBrightness,InstanceName FROM WmiMonitorBrightness")
    try:
        nxt = vcall(en, 4, c_long, c_long, c_ulong, POINTER(c_void_p), POINTER(c_ulong))
        while True:
            obj = c_void_p()
            ret = c_ulong()
            hr = nxt(en, -1, 1, byref(obj), byref(ret))
            if hr != 0 or not ret.value or not obj.value:
                release(obj)
                break
            try:
                if _wmi_get(obj, "Active"):
                    val = _wmi_get(obj, "CurrentBrightness")
                    inst = _wmi_get(obj, "InstanceName")
                    if val is not None:
                        return int(val), inst
            finally:
                release(obj)
        return None, None
    finally:
        release(en)


def wmi_brightness(write=None):
    svc = _wmi_connect()
    try:
        current, inst_name = _wmi_read_active(svc)
        if write is None:
            return current
        if inst_name is None:
            raise OSError("No active WMI brightness control")
        requested = max(1, min(100, int(write)))
        relpath = None
        en = _wmi_query(svc, "SELECT InstanceName FROM WmiMonitorBrightnessMethods")
        try:
            nxt = vcall(en, 4, c_long, c_long, c_ulong, POINTER(c_void_p), POINTER(c_ulong))
            while True:
                obj = c_void_p()
                ret = c_ulong()
                hr = nxt(en, -1, 1, byref(obj), byref(ret))
                if hr != 0 or not ret.value or not obj.value:
                    release(obj)
                    break
                try:
                    if _wmi_get(obj, "InstanceName") == inst_name:
                        relpath = _wmi_get(obj, "__RELPATH")
                        break
                finally:
                    release(obj)
        finally:
            release(en)
        if not relpath:
            raise OSError("No active WMI brightness control")
        bcls = oleaut32.SysAllocString("WmiMonitorBrightnessMethods")
        bpath = oleaut32.SysAllocString(relpath)
        bmeth = oleaut32.SysAllocString("WmiSetBrightness")
        cls_obj = c_void_p()
        in_sig = c_void_p()
        in_inst = c_void_p()
        out_inst = c_void_p()
        try:
            _check_hr(
                vcall(svc, 6, c_long, c_void_p, c_long, c_void_p, POINTER(c_void_p), c_void_p)(
                    svc, bcls, 0, None, byref(cls_obj), None
                ),
                "GetObject",
            )
            _check_hr(
                vcall(cls_obj, 19, c_long, c_wchar_p, c_long, POINTER(c_void_p), c_void_p)(
                    cls_obj, "WmiSetBrightness", 0, byref(in_sig), None
                ),
                "GetMethod",
            )
            _check_hr(
                vcall(in_sig, 15, c_long, c_long, POINTER(c_void_p))(in_sig, 0, byref(in_inst)),
                "SpawnInstance",
            )
            vt_to = VARIANT(3, 0, 0, 0, 0, 0)
            vt_br = VARIANT(17, 0, 0, 0, requested, 0)
            _check_hr(
                vcall(in_inst, 5, c_long, c_wchar_p, c_long, POINTER(VARIANT), c_long)(
                    in_inst, "Timeout", 0, byref(vt_to), 0
                ),
                "Put Timeout",
            )
            _check_hr(
                vcall(in_inst, 5, c_long, c_wchar_p, c_long, POINTER(VARIANT), c_long)(
                    in_inst, "Brightness", 0, byref(vt_br), 0
                ),
                "Put Brightness",
            )
            _check_hr(
                vcall(svc, 24, c_long, c_void_p, c_void_p, c_long, c_void_p, c_void_p, POINTER(c_void_p), c_void_p)(
                    svc, bpath, bmeth, 0, None, in_inst, byref(out_inst), None
                ),
                "ExecMethod",
            )
            if out_inst.value:
                rv = _wmi_get(out_inst, "ReturnValue")
                if rv:
                    raise OSError("Screen rejected brightness")
        finally:
            release(out_inst)
            release(in_inst)
            release(in_sig)
            release(cls_obj)
            oleaut32.SysFreeString(bmeth)
            oleaut32.SysFreeString(bpath)
            oleaut32.SysFreeString(bcls)
        actual, _ = _wmi_read_active(svc)
        if actual != requested:
            time.sleep(0.14)
            actual, _ = _wmi_read_active(svc)
        if actual != requested:
            raise OSError("Brightness read-back mismatch")
        return actual
    finally:
        release(svc)
