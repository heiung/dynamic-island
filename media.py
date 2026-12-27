"""Windows media sessions, peak meter and a loopback-only live caption receiver."""
import asyncio
from hashlib import sha256
import json
import logging
import math
import queue
import re
import threading
import time
import unicodedata
from dataclasses import dataclass, replace
from datetime import datetime, timezone

from PySide6.QtCore import QObject, Signal
import wincom
from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as Manager
from winrt.windows.storage.streams import DataReader

ORIGIN = "chrome-extension://fpphpfjcfknomamaacdgofeodbinelig"
PORT = 49378
now = time.monotonic

@dataclass(frozen=True)
class Track:
    title: str = ""
    artist: str = ""
    source: str = ""
    playing: bool = False
    position: float = 0
    duration: float = 0
    rate: float = 1
    stamp: float = 0
    art: bytes = b""
    seek: bool = False
    prev: bool = False
    next: bool = False
    native: bool = True

    def elapsed(self, at=None):
        t = now() if at is None else at
        p = self.position + ((t - self.stamp)*self.rate if self.playing and self.stamp else 0)
        return max(0, min(p, self.duration) if self.duration else p)

class PlaybackClock:
    """Keep a monotonic anchor between sparse Windows media timeline updates."""
    def __init__(self):
        self.key = self.raw = self.anchor = None
        self.browser_stamp = 0

    def read(self, track, age, browser=None, at=None):
        t = now() if at is None else at
        key = (track.source,track.title,track.artist)
        same = self.key == key
        raw = track.position
        previous = self.anchor if same else None
        if not same:
            self.browser_stamp = 0
        # A repeated position with a fresh wall-clock timestamp isn't a seek.
        if previous and raw == self.raw:
            pos = previous.elapsed(t)
        else:
            pos = raw
            if track.playing and 0 <= age <= track.duration and raw+age*track.rate <= track.duration:
                pos += age*track.rate
        if browser and matching(browser.title,track.title) and 0 <= t-browser.stamp < 3:
            if browser.stamp > self.browser_stamp and browser.playing == track.playing:
                pos = browser.elapsed(t)
                self.browser_stamp = browser.stamp
            track = replace(track,duration=browser.duration,rate=browser.rate)
        elif previous and not track.duration and raw == self.raw:
            track = replace(track,duration=previous.duration)
        self.raw, self.key = raw, key
        self.anchor = replace(track,position=pos,stamp=t)
        return self.anchor

def browser_time(data, stamp):
    values = [data.get(k) for k in ("position","duration","rate")]
    if not all(type(v) in (int,float) and math.isfinite(v) for v in values):
        return None
    pos,duration,rate = values
    if not (0 <= pos <= duration and 0 < duration < 31536000 and 0 < rate <= 16):
        return None
    return Track(data["title"][:350],data["artist"][:160],data["site"],
                 data.get("playing") is True,pos,duration,rate,stamp,native=False)

def simple(s):
    return re.sub(r'[^\w]', '', unicodedata.normalize("NFKC",s).casefold())

def matching(a, b):
    a,b = simple(a),simple(b)
    return bool(a and b and (a == b or (min(len(a),len(b)) >= 4 and (a in b or b in a))))

class _CommandQueue:
    def __init__(self):
        self._q = queue.SimpleQueue()
        self._loop = None
        self._event = None

    def attach(self, loop, event):
        self._loop = loop
        self._event = event

    def detach(self):
        self._loop = None
        self._event = None

    def wake(self):
        loop = self._loop
        event = self._event
        if loop and event and not loop.is_closed():
            try:
                loop.call_soon_threadsafe(event.set)
            except RuntimeError:
                pass

    def put(self, item):
        self._q.put(item)
        self.wake()

    def get(self):
        return self._q.get()

    def get_nowait(self):
        return self._q.get_nowait()

    def empty(self):
        return self._q.empty()

class Sound:
    def __init__(self):
        self.expiry = 0
        self.enum = None
        self.volume = None
        self.meter = None

    def close(self):
        if self.meter:
            self.meter.close()
            self.meter = None
        if self.volume:
            self.volume.close()
            self.volume = None
        if self.enum:
            self.enum.close()
            self.enum = None
        self.expiry = 0

    def refresh(self):
        if now() > self.expiry or self.volume is None or self.meter is None:
            old_v, old_m = self.volume, self.meter
            self.volume = self.meter = None
            if old_m:
                old_m.close()
            if old_v:
                old_v.close()
            if self.enum is None:
                self.enum = wincom.AudioEnumerator()
            try:
                self.volume, self.meter = self.enum.default_speaker_and_meter()
                self.expiry = now()+15
            except Exception:
                self.close()
                raise

    def level(self):
        try:
            self.refresh()
            return min(1.,max(0.,self.meter.GetPeakValue())) ** .55
        except Exception:
            return 0.

    def change(self, delta):
        self.refresh()
        value = min(1., max(0.,self.volume.GetMasterVolumeLevelScalar()+delta))
        self.volume.SetMasterVolumeLevelScalar(value,None)
        return round(value*100)

async def artwork(ref):
    if not ref:
        return b""
    stream = await ref.open_read_async()
    try:
        if not 0 < stream.size < 6_000_000:
            return b""
        reader = DataReader(stream.get_input_stream_at(0))
        try:
            data = bytearray(await reader.load_async(stream.size))
            reader.read_bytes(data)
            return bytes(data)
        finally:
            reader.close()
    finally:
        stream.close()

class Media(QObject):
    update = Signal(object)
    message = Signal(str)
    caption = (0, "", "", "", "")
    browser = None

    def __init__(self):
        super().__init__()
        self.commands = _CommandQueue()
        self._stopping = False

    @property
    def stopping(self):
        return self._stopping

    @stopping.setter
    def stopping(self, value):
        self._stopping = bool(value)
        if self._stopping:
            self.commands.wake()

    def start(self):
        threading.Thread(target=self.worker,daemon=True).start()

    def worker(self):
        with wincom.coinit():
            asyncio.run(self.run())

    async def _reply(self, writer, status, text):
        writer.write(f"HTTP/1.1 {status} {text}\r\nContent-Length: 0\r\nConnection: close\r\n\r\n".encode("ascii"))
        await writer.drain()

    async def _handle_caption(self, reader, writer):
        try:
            raw = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), timeout=1.0)
            if len(raw) > 4096:
                await self._reply(writer, 400, "Bad Request")
                return
            lines = raw[:-4].decode("latin-1").split("\r\n")
            req = lines[0].split(" ")
            if len(req) < 2 or req[0] != "POST" or req[1] != "/line":
                await self._reply(writer, 403, "Forbidden")
                return
            headers = {}
            for line in lines[1:]:
                if ":" in line:
                    k, v = line.split(":", 1)
                    headers[k.strip().lower()] = v.strip()
            ctype = headers.get("content-type", "").split(";", 1)[0].strip().lower()
            if (headers.get("origin") != ORIGIN
                    or headers.get("host") != f"127.0.0.1:{PORT}"
                    or ctype != "application/json"):
                await self._reply(writer, 403, "Forbidden")
                return
            size = int(headers.get("content-length", "0"))
            if not 0 < size <= 8192:
                raise ValueError
            body = await asyncio.wait_for(reader.readexactly(size), timeout=1.0)
            obj = json.loads(body)
            if not isinstance(obj,dict) or obj.get("site") not in ("YouTube","Spotify"):
                raise ValueError
            if not all(isinstance(obj.get(k), str) for k in ("title","line","artist")):
                raise ValueError
            stamp = now()
            self.caption = (stamp, obj["title"][:350], obj["line"][:450], obj["site"], obj["artist"][:160])
            self.browser = browser_time(obj,stamp)
            await self._reply(writer, 204, "No Content")
        except (ValueError, TypeError, OSError, OverflowError, asyncio.TimeoutError,
                asyncio.IncompleteReadError, asyncio.LimitOverrunError):
            try:
                await self._reply(writer, 400, "Bad Request")
            except OSError:
                pass
        finally:
            try:
                writer.close()
                await writer.wait_closed()
            except OSError:
                pass

    async def run(self):
        loop = asyncio.get_running_loop()
        wake = asyncio.Event()
        self.commands.attach(loop, wake)
        server = None
        try:
            server = await asyncio.start_server(self._handle_caption, "127.0.0.1", PORT, limit=8192)
        except OSError:
            logging.exception("Caption port unavailable")
            try:
                self.message.emit("Cổng phụ đề đang bận")
            except RuntimeError:
                pass
        manager = None
        clock = PlaybackClock()
        last_key, last_art_digest = None, None
        idle_emitted = False
        try:
            while not self._stopping:
                wake.clear()
                s = None
                try:
                    if not manager:
                        manager = await Manager.request_async()
                    sessions = list(manager.get_sessions())
                    current = manager.get_current_session()
                    if current:
                        sessions.insert(0,current)
                    s = next((x for x in sessions if x.get_playback_info().playback_status == 4), current or next(iter(sessions),None))
                    while not self.commands.empty():
                        action, param = self.commands.get()
                        if s is None:
                            continue
                        if action == "seek":
                            ok = await s.try_change_playback_position_async(int(param*10000000))
                        else:
                            ok = await getattr(s,"try_"+action+"_async")()
                        if not ok:
                            self.message.emit("Trình phát chưa hỗ trợ")
                    if not s:
                        last_key, last_art_digest = None, None
                        clock = PlaybackClock()
                        browser = self.browser
                        if browser and now()-browser.stamp<3:
                            self.update.emit(browser)
                            idle_emitted = False
                        elif not idle_emitted:
                            self.update.emit(Track())
                            idle_emitted = True
                    else:
                        idle_emitted = False
                        props = await s.try_get_media_properties_async()
                        if not props:
                            try:
                                await asyncio.wait_for(wake.wait(), timeout=0.35)
                            except asyncio.TimeoutError:
                                pass
                            continue
                        info, tl = s.get_playback_info(),s.get_timeline_properties()
                        controls = info.controls
                        key = (props.title,props.artist,s.source_app_user_model_id)
                        emit_art = b""
                        if key != last_key or (last_art_digest is None and props.thumbnail):
                            try:
                                art_bytes = await artwork(props.thumbnail)
                            except Exception:
                                art_bytes = b""
                            last_key = key
                            if art_bytes:
                                last_art_digest = sha256(art_bytes).digest()
                                emit_art = art_bytes
                            else:
                                last_art_digest = None
                        playing = info.playback_status == 4
                        rate = info.playback_rate or 1.
                        duration = next((d for d in (tl.end_time.total_seconds(),tl.max_seek_time.total_seconds()) if 0 < d < 31536000),0)
                        pos = max(0,tl.position.total_seconds())
                        age = (datetime.now(timezone.utc)-tl.last_updated_time).total_seconds()
                        tr = Track(*key,playing,pos,duration,rate,now(),emit_art,
                            controls.is_playback_position_enabled,controls.is_previous_enabled,controls.is_next_enabled)
                        self.update.emit(clock.read(tr,age,self.browser))
                    try:
                        await asyncio.wait_for(wake.wait(), timeout=0.8 if s else 1.5)
                    except asyncio.TimeoutError:
                        pass
                except RuntimeError:
                    break
                except Exception:
                    logging.exception("Media session unavailable")
                    manager = None
                    try:
                        await asyncio.wait_for(wake.wait(), timeout=3.0)
                    except asyncio.TimeoutError:
                        pass
        finally:
            self.commands.detach()
            if server is not None:
                server.close()
                try:
                    await server.wait_closed()
                except OSError:
                    pass
