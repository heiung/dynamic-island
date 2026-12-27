"""Local, time-coded lyrics. No lookups or remote lyric storage."""
from bisect import bisect_right
from dataclasses import dataclass
from pathlib import Path
from html import unescape
import re
import unicodedata

STAMP = r"(?:\d+:)?\d{1,4}:\d{2}(?:[.,]\d{1,3})?"
LINE = re.compile(r"\[("+STAMP+r")\]")
WORD = re.compile(r"<("+STAMP+r")>")
RANGE = re.compile(r"("+STAMP+r")\s*-->\s*("+STAMP+r")")
FORMATS = (".lrc",".vtt",".srt")

def seconds(value):
    result=0.
    for v in value.replace(",",".").split(":"):
        result=result*60+float(v)
    return result

def clean(value):
    return unescape(re.sub(r"<[^>]*>","",value)).replace("\n"," ")

@dataclass(frozen=True)
class Cue:
    start: float
    end: float
    text: str
    words: tuple

    def highlight(self,t):
        """Character index of the next word, or None for plain captions."""
        if not self.words:
            return None
        idx=bisect_right(self.words,(t,1<<30))
        if idx==0:
            return 0
        return self.words[idx][1] if idx<len(self.words) else len(self.text)

def parse(data):
    data=data.lstrip("\ufeff").replace("\r\n","\n").replace("\r","\n")
    rows=[]
    offset=re.search(r"(?i)\[offset:\s*([+-]?\d+)\]",data)
    shift=int(offset[1])/1000 if offset else 0
    if "-->" in data:
        for block in re.split(r"\n[ \t]*\n",data):
            lines=block.splitlines()
            for i,line in enumerate(lines):
                match=RANGE.search(line)
                if match:
                    rows.append((seconds(match[1]),seconds(match[2])," ".join(lines[i+1:]),0))
                    break
    else:
        for line in data.splitlines():
            stamps=LINE.findall(line)
            if not stamps:
                continue
            body=LINE.sub("",line).strip()
            for stamp in stamps:
                start=seconds(stamp)
                rows.append((start,None,body,start-seconds(stamps[0])))
    rows.sort(key=lambda r:r[0])
    cues=[]
    for i,(start,end,body,delta) in enumerate(rows):
        if end is None:
            end=rows[i+1][0] if i+1<len(rows) else float("inf")
        parts=WORD.split(body)
        text=clean(parts[0])
        words=[(start-shift,0)] if len(parts)>1 and text.strip() else []
        for k in range(1,len(parts),2):
            at=seconds(parts[k])+delta
            if parts[k+1].strip():
                words.append((at-shift,len(text)))
                text+=clean(parts[k+1])
            elif k+2==len(parts):
                end=min(end,at)
        if text.strip() and end>start:
            cues.append(Cue(start-shift,end-shift,text.rstrip(),tuple(sorted(words))))
    if not cues:
        raise ValueError("Không có dòng nào kèm thời gian.")
    return cues

def normal(s):
    return re.sub(r"[\W_]+","",unicodedata.normalize("NFKC",s).casefold())

class Lyrics:
    def __init__(self,folder):
        self.folder=Path(folder)
        self.folder.mkdir(exist_ok=True)
        self.reset()

    def reset(self):
        self.path=None
        self.cues=[]
        self.starts=[]

    def load(self,path):
        path=Path(path)
        if path.suffix.lower() not in FORMATS or path.stat().st_size>2_000_000:
            raise ValueError("Chọn LRC, SRT hoặc VTT tối đa 2 MB.")
        raw=path.read_bytes()
        cues=parse(raw.decode("utf-16" if raw.startswith((b"\xff\xfe",b"\xfe\xff")) else "utf-8-sig"))
        self.path=path
        self.cues=cues
        self.starts=[cue.start for cue in cues]

    def find(self,title,artist):
        if not title:
            return
        files={normal(p.stem):p for p in self.folder.iterdir() if p.suffix.lower() in FORMATS and p.is_file()}
        for name in (artist+" "+title,title+" "+artist,title):
            if normal(name) in files:
                self.load(files[normal(name)])
                return

    def at(self,t):
        index=bisect_right(self.starts,t)-1
        if index<0 or self.cues[index].end<=t:
            return "",None
        cue=self.cues[index]
        return cue.text,cue.highlight(t)
