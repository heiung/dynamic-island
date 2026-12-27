"""Check HTTPS streaming, status handling and IQAir without using private data."""
import ctypes
import io
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch
from urllib.error import HTTPError

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT/".deps")]
import air
import update_core as core
import windows_http as net


def response(status, data):
    payload = io.BytesIO(data)
    def read(request, buf, size, count):
        piece = payload.read(min(size, 17))
        ctypes.memmove(buf, piece, len(piece))
        count._obj.value = len(piece)
    def headers(request, query, name, code, length, index):
        code._obj.value = status
    return patch.multiple(net, _open=lambda *args: 1, _connect=lambda *args: 2,
                          _request=lambda *args: 3, _timeouts=lambda *args: True,
                          _send=lambda *args: True, _receive=lambda *args: True,
                          _headers=headers, _read=read)


if __name__ == "__main__":
    # A packaged check must verify the child's output in the UI process.
    result = SimpleNamespace(returncode=0, stdout=b'{"payload":"e30=","signature":""}')
    with (patch.object(Path, "is_file", return_value=True),
          patch.object(core.sys, "flags", SimpleNamespace(isolated=True)),
          patch.object(core.subprocess, "run", return_value=result) as run):
        try:
            core.background_latest()
            raise AssertionError("Unsigned metadata accepted from helper")
        except ValueError as exc:
            assert "signature" in str(exc)
        run.side_effect = OSError("Cannot start helper")
        with patch.object(core, "latest", return_value=({}, b"direct")):
            assert core.background_latest() == ({}, b"direct")

    for url in ("http://example.org/", "https://user@example.org"):
        try:
            with core.fetch(url):
                raise AssertionError("Invalid URL accepted")
        except ValueError:
            pass

    closed = []
    with patch.object(net, "_close", closed.append):
        with response(200, bytes(65537)):
            try:
                core.latest()
                raise AssertionError("Oversized metadata accepted")
            except ValueError as exc:
                assert "Oversized" in str(exc)
        assert closed == [3, 2, 1]
        closed.clear()
        with response(404, bytes(6000)):
            try:
                with core.fetch("https://example.org/?key=private"):
                    raise AssertionError("HTTP error accepted")
            except HTTPError as exc:
                assert exc.code == 404 and len(exc.read()) == 4096 and "private" not in str(exc)
        assert closed == [3, 2, 1]
        wx = dict(tp=27, hu=69, ic="02d", ws=1, pr=1008)
        data = dict(city="Hanoi", current=dict(weather=wx, pollution=dict(aqius=74)))
        with response(200, json.dumps(dict(status="success", data=data)).encode()):
            reading = air.fetch_iqair(0, 0, "test/key")
            assert (reading.temp, reading.humidity, reading.aqius) == (27, 69, 74)
        with response(429, b'{"data":{"message":"call_limit_reached"}}'):
            try:
                air.fetch_iqair(0, 0, "test/key")
                raise AssertionError("Missing quota error")
            except RuntimeError as exc:
                assert "hạn mức" in str(exc)
    print("HTTPS streaming, cleanup, response limits and IQAir handling OK")
