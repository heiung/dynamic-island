"""Streaming HTTPS GETs using Windows system proxy and certificate settings."""
import ctypes as C
import io
from contextlib import ExitStack, contextmanager
from ctypes.wintypes import BOOL, DWORD, LPCWSTR, WORD
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit

_http = C.WinDLL("winhttp", use_last_error=True)
PTR = C.c_void_p
OUT = C.POINTER(DWORD)
AUTOMATIC_PROXY = 4
SECURE = 0x00800000
REFRESH = 0x00000100
STATUS_NUMBER = 19 | 0x20000000  # WINHTTP_QUERY_STATUS_CODE | WINHTTP_QUERY_FLAG_NUMBER


def _check(result, fn, args):
    if not result:
        raise URLError(C.WinError(C.get_last_error()))
    return result


def _bind(name, result, *args):
    fn = getattr(_http, "WinHttp" + name)
    fn.argtypes = args
    fn.restype = result
    fn.errcheck = _check
    return fn


_open = _bind("Open", PTR, LPCWSTR, DWORD, LPCWSTR, LPCWSTR, DWORD)
_timeouts = _bind("SetTimeouts", BOOL, PTR, C.c_int, C.c_int, C.c_int, C.c_int)
_connect = _bind("Connect", PTR, PTR, LPCWSTR, WORD, DWORD)
_request = _bind("OpenRequest", PTR, PTR, LPCWSTR, LPCWSTR, LPCWSTR, LPCWSTR, PTR, DWORD)
_send = _bind("SendRequest", BOOL, PTR, LPCWSTR, DWORD, PTR, DWORD, DWORD, C.c_size_t)
_receive = _bind("ReceiveResponse", BOOL, PTR, PTR)
_headers = _bind("QueryHeaders", BOOL, PTR, DWORD, LPCWSTR, PTR, OUT, OUT)
_read = _bind("ReadData", BOOL, PTR, PTR, DWORD, OUT)
_close = _bind("CloseHandle", BOOL, PTR)


class _Stream(io.RawIOBase):
    def __init__(self, request):
        self.request = request

    def readable(self):
        return True

    def readinto(self, buf):
        if self.closed:
            raise ValueError("Closed response")
        if not len(buf):
            return 0
        count = DWORD()
        _read(self.request, C.byref(C.c_char.from_buffer(buf)), min(len(buf), 131072), C.byref(count))
        return count.value


@contextmanager
def get(url, agent, timeout):
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname or parts.username is not None:
        raise ValueError("Expected an HTTPS URL")
    path = parts.path or "/"
    if parts.query:
        path += "?" + parts.query
    with ExitStack() as stack:
        session = _open(agent, AUTOMATIC_PROXY, None, None, 0)
        stack.callback(_close, session)
        _timeouts(session, *([int(timeout * 1000)] * 4))
        conn = _connect(session, parts.hostname, parts.port or 443, 0)
        stack.callback(_close, conn)
        # Retain WinHTTP certificate validation and its default ban on HTTPS downgrades.
        request = _request(conn, "GET", path, None, None, None, SECURE | REFRESH)
        stack.callback(_close, request)
        _send(request, None, 0, None, 0, 0, 0)
        _receive(request, None)
        status = DWORD()
        length = DWORD(C.sizeof(status))
        _headers(request, STATUS_NUMBER, None, C.byref(status), C.byref(length), None)
        stream = stack.enter_context(io.BufferedReader(_Stream(request)))
        if status.value != 200:
            # Keep error payloads bounded and never expose the IQAir query string.
            raise HTTPError(parts.hostname, status.value, "HTTP error", {}, io.BytesIO(stream.read(4096)))
        yield stream
