"""Windows media sessions, peak meter and a loopback-only live caption receiver."""
import asyncio
import ctypes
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
from http.server import BaseHTTPRequestHandler, HTTPServer

from PySide6.QtCore import QObject, Signal
import comtypes
from pycaw.pycaw import AudioUtilities, IAudioMeterInformation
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

class Capture(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(1)
        super().setup()

    def log_message(self, *args):
        pass

    def do_POST(self):
        if (self.path != "/line" or self.headers.get("Origin") != ORIGIN
                or self.headers.get("Host") != "127.0.0.1:%s" % PORT
                or self.headers.get_content_type() != "application/json"):
            self.send_error(403)
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 8192:
                raise ValueError
            obj = json.loads(self.rfile.read(size))
            if not isinstance(obj,dict) or obj.get("site") not in ("YouTube","Spotify"):
                raise ValueError
            if not all(isinstance(obj.get(k), str) for k in ("title","line","artist")):
                raise ValueError
            stamp = now()
            self.server.media.caption = (stamp, obj["title"][:350], obj["line"][:450], obj["site"], obj["artist"][:160])
            self.server.media.browser = browser_time(obj,stamp)
            self.send_response(204)
            self.end_headers()
        except (ValueError, TypeError, OSError, OverflowError):
            self.send_error(400)

class Sound:
    def __init__(self):
        self.expiry = 0

    def refresh(self):
        if now() > self.expiry:
            output = AudioUtilities.GetSpeakers()
            self.volume = output.EndpointVolume
            self.meter = output._dev.Activate(IAudioMeterInformation._iid_, comtypes.CLSCTX_ALL, None).QueryInterface(IAudioMeterInformation)
            self.expiry = now()+8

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
        self.commands = queue.SimpleQueue()
        self.stopping = False

    def start(self):
        try:
            server = HTTPServer(("127.0.0.1",PORT),Capture)
            server.media = self
            threading.Thread(target=server.serve_forever, daemon=True).start()
        except OSError:
            logging.exception("Caption port unavailable")
            self.message.emit("Cổng phụ đề đang bận")
        threading.Thread(target=self.worker,daemon=True).start()

    def worker(self):
        comtypes.CoInitializeEx(0)
        try:
            asyncio.run(self.run())
        finally:
            comtypes.CoUninitialize()

    async def run(self):
        manager = None
        clock = PlaybackClock()
        last_key, art = None, b""
        while not self.stopping:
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
                    last_key, art = None, b""
                    clock = PlaybackClock()
                    browser = self.browser
                    self.update.emit(browser if browser and now()-browser.stamp<3 else Track())
                else:
                    props = await s.try_get_media_properties_async()
                    if not props:
                        await asyncio.sleep(.3)
                        continue
                    info, tl = s.get_playback_info(),s.get_timeline_properties()
                    controls = info.controls
                    key = (props.title,props.artist,s.source_app_user_model_id)
                    if key != last_key or (not art and props.thumbnail):
                        try:
                            art = await artwork(props.thumbnail)
                        except Exception:
                            art = b""
                        last_key = key
                    playing = info.playback_status == 4
                    rate = info.playback_rate or 1.
                    duration = next((d for d in (tl.end_time.total_seconds(),tl.max_seek_time.total_seconds()) if 0 < d < 31536000),0)
                    pos = max(0,tl.position.total_seconds())
                    age = (datetime.now(timezone.utc)-tl.last_updated_time).total_seconds()
                    tr = Track(*key,playing,pos,duration,rate,now(),art,
                        controls.is_playback_position_enabled,controls.is_previous_enabled,controls.is_next_enabled)
                    self.update.emit(clock.read(tr,age,self.browser))
                for _ in range(10 if s else 18):
                    await asyncio.sleep(.05)
                    if not self.commands.empty():
                        break
            except Exception:
                logging.exception("Media session unavailable")
                manager = None
                await asyncio.sleep(3)
