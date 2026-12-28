"""Exercise a disposable per-user Task Scheduler entry and a temporary Startup folder."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT/".deps"), str(ROOT/"distribution")]
import autorun
from uninstall import make_shortcut, shortcut
from comtypes.persist import IPersistFile

with TemporaryDirectory(prefix="Kenamic đăng nhập ") as td:
    root = Path(td).resolve()
    marker = root/"launched.txt"
    (root/"island.py").write_text(
        'from pathlib import Path\nimport sys\n'
        'assert sys.flags.dont_write_bytecode\n'
        'assert Path.cwd() == Path(__file__).parent\n'
        'Path("launched.txt").write_text("OK")\n', encoding="utf8")
    link = root/"Kenamic.lnk"
    for code in (2, 3, 6, 7):
        with patch("winreg.OpenKey"), patch("winreg.QueryValueEx", return_value=(bytes([code]), 3)):
            assert autorun.approved(link) == (code in (2, 6))
    job = autorun.LogonTask(root)
    assert job.find() is None
    with patch.object(autorun, "startup_link", return_value=link), patch.object(autorun, "approved", return_value=True):
        try:
            autorun.migrate(root)
            autorun.install(root, False)
            assert job.find() is None and not autorun.enabled(root)
            make_shortcut(root, link)
            with patch.object(autorun, "approved", return_value=False):
                autorun.migrate(root)
                assert link.exists() and not autorun.enabled(root) and job.find() is None
            with patch.object(autorun.LogonTask, "enable", side_effect=OSError), patch.object(autorun.LOG, "warning") as log:
                autorun.migrate(root)
                assert log.called and link.exists() and autorun.enabled(root)
            autorun.migrate(root)
            assert not link.exists() and autorun.enabled(root)
            task = job.find()
            d = task.Definition
            assert d.Principal.LogonType == 3 and d.Principal.RunLevel == 0
            assert d.Triggers.Count == 1
            tr = d.Triggers.Item(1)
            assert tr.Type == 9 and tr.Enabled and tr.Delay == "PT3S" and tr.UserId.casefold() == job.user.casefold()
            assert not d.Settings.DisallowStartIfOnBatteries and not d.Settings.StopIfGoingOnBatteries
            assert d.Settings.ExecutionTimeLimit == "PT0S" and d.Settings.MultipleInstances == 2
            assert not d.Settings.Hidden
            assert Path(d.Actions.Item(1).Path) == Path(sys.executable).with_name("pythonw.exe")
            task.Run(None)
            until = time.monotonic()+15
            while time.monotonic()<until:
                if marker.exists() and marker.read_bytes()==b"OK" and job.find().State==3:
                    break
                time.sleep(.1)
            assert marker.read_bytes()==b"OK" and job.find().LastTaskResult==0
            print("User logon, limited rights, battery, delay, single instance and actual launch OK")
            task.Enabled = False
            make_shortcut(root, link)
            autorun.migrate(root)
            assert not link.exists() and not autorun.enabled(root)
            autorun.configure(root, True)
            assert autorun.enabled(root)
            autorun.configure(root, False)
            assert not autorun.enabled(root) and job.find() is None
            # The source installer used to omit -B.
            make_shortcut(root, link)
            obj = shortcut(link)
            obj.SetArguments(f'"{root / "island.py"}"')
            obj.QueryInterface(IPersistFile).Save(str(link), True)
            autorun.migrate(root)
            assert not link.exists() and autorun.enabled(root)
            make_shortcut(ROOT, link)
            autorun.configure(root, False)
            assert link.exists() and not autorun.enabled(root)
            autorun.install(root, True)
            assert link.exists() and autorun.enabled(root)
            autorun.configure(root, False)
            assert job.find() is None and link.exists()
            print("Migration, opt-out, registration failure, re-enable, unrelated link and removal OK")
        finally:
            if job.find():
                job.folder.DeleteTask(job.name, 0)
