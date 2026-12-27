"""Run an isolated copy of a release ZIP on Windows. No system installation or playback changes."""
from pathlib import Path
import argparse, os, subprocess, sys, tempfile, zipfile, shutil, statistics, time, json

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/".deps"))
import psutil  # benchmark host only, never loaded by the measured process

# Keep Windows services and update checks active. For the idle test let the
# session manager enumerate real sessions but report none to Kenamic.
PROBE = """
from island import *
import json
import media
from hub import Panel

app=QApplication([])
QPixmapCache.setCacheLimit(2048)
app.setQuitOnLastWindowClosed(False)
app.setWindowIcon(QIcon(str(icon_file())))
frames=[]
class MeasuredIsland(Island):
    def paintEvent(self, event):
        start=now()
        super().paintEvent(event)
        frames.append((start,now()-start))

if sys.argv[1]=='idle':
    media.PORT=0  # Avoid competing with a running Kenamic for browser captions.
    Real=media.Manager
    class Empty:
        @classmethod
        async def request_async(cls):
            obj=cls()
            obj.real=await Real.request_async()
            return obj
        def get_sessions(self):
            self.real.get_sessions()
            return []
        def get_current_session(self):
            self.real.get_current_session()
            return None
    media.Manager=Empty

b=MeasuredIsland()
app.setApplicationName(b.brand)
b.start()
start=now()
def report():
    print(json.dumps(dict(t=now()-start,visible=b.isVisible(),playing=b.track.playing,
        reduced=b.reduce,card=b.card.isVisible(),theme=b.theme,hover=b.underMouse(),
        panel=bool(b.hub.panel and b.hub.panel.isVisible()),update=b.hub.updates.phase)),flush=True)
def panel():
    p=b.hub.panel=Panel(b.hub)
    p.setAttribute(Qt.WA_ShowWithoutActivating)
    p.tab(0)
    p.sync()
    p.move(anchor(p,b))
    p.show()
extra=int(sys.argv[2])-24
for sec in (8,17,24,33,40+extra,45+extra,52+extra):
    QTimer.singleShot(sec*1000,report)
QTimer.singleShot(43000+extra*1000,panel)
QTimer.singleShot(48000+extra*1000,lambda:b.hub.panel.hide())
QTimer.singleShot(55000+extra*1000,app.quit)
print('ready',flush=True)
app.exec()
b.hub.stop()
b.dock.stopping=b.media.stopping=True
b.sound.close()
b.tray.hide()
print(json.dumps([(t-start,d) for t,d in frames]),flush=True)
"""

def run(folder,mode,seconds):
    extra=seconds-24
    env=os.environ.copy()
    env.pop("IQAIR_API_KEY",None)
    (folder/"measure.py").write_text(PROBE,encoding="utf8")
    shutil.copyfile(folder/"defaults.ini",folder/"preferences.ini")
    with subprocess.Popen([folder/"runtime/python.exe","-B",folder/"measure.py",mode,str(seconds)],
            env=env,cwd=folder,stdout=subprocess.PIPE,encoding="utf8",errors="replace",
            creationflags=subprocess.CREATE_NO_WINDOW) as proc:
        try:
            ps=psutil.Process(proc.pid)
            assert proc.stdout.readline().strip()=="ready"
            start=time.monotonic()
            samples=[]
            while time.monotonic()-start<54+extra and proc.poll() is None:
                m=ps.memory_full_info()
                cp=ps.cpu_times()
                samples.append((time.monotonic()-start,m.wset/2**20,m.uss/2**20,m.private/2**20,
                                ps.num_handles(),cp.user+cp.system))
                time.sleep(.5)
            lines=proc.communicate(timeout=12)[0].splitlines()
            assert proc.returncode==0 and lines
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=8)
    frames=json.loads(lines[-1])
    states=[json.loads(line) for line in lines[:-1]]
    for s in states: print(s)
    print('period | median working set / unique / private commit (MiB) / handles | CPU % of one core | FPS | frame gap p95 / paint p50 / p95 (ms)')
    for name,a,b in [('early',6,11.8),('steady',18,42+extra),('panel',44+extra,47.8+extra),('closed',50+extra,54+extra)]:
        group=[r for r in samples if a<r[0]<b]
        draws=[(t,d) for t,d in frames if a<t<b]
        assert len(draws)>2, 'Need visible animated taskbar'
        gaps=[(t2-t1)*1000 for (t1,_),(t2,_) in zip(draws,draws[1:])]
        paint=[d*1000 for _,d in draws]
        print(name,[round(statistics.median(c),2) for c in list(zip(*group))[1:5]],
              round(100*(group[-1][-1]-group[0][-1])/(group[-1][0]-group[0][0]),3),
              round(1000/statistics.mean(gaps),2),
              [round(n,3) for n in (statistics.quantiles(gaps,n=20)[18],statistics.median(paint),
                                      statistics.quantiles(paint,n=20)[18])])

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",type=Path)
    parser.add_argument("mode",choices=("idle","live"),default="idle",nargs="?")
    parser.add_argument("--seconds",type=int,default=24,help="Steady interval, at least 24 seconds")
    args=parser.parse_args()
    if args.seconds<24:
        parser.error("Allow at least 24 s of steady-state sampling")
    path=args.archive
    with tempfile.TemporaryDirectory(prefix="Kenamic-perf-") as temp:
        with zipfile.ZipFile(path) as z:
            print(path,path.stat().st_size,sum(i.file_size for i in z.infolist()),flush=True)
            z.extractall(temp)
        run(Path(temp)/"Kenamic",args.mode,args.seconds)
