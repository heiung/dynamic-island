"""Per-user Kenamic logon task and migration of pre-1.5.1 shortcuts."""
import ctypes
import hashlib
import logging
from pathlib import Path
import sys
import winreg

LOGON_TRIGGER = 9
INTERACTIVE_TOKEN = 3
CREATE, UPDATE = 2, 4
SOURCE = "Kenamic.Windows.Logon"
LOG = logging.getLogger("startup")


def startup_link():
    path = ctypes.create_unicode_buffer(260)
    # CSIDL_STARTUP follows folder redirection without loading COM at every launch.
    if ctypes.windll.shell32.SHGetFolderPathW(None, 7 | 0x4000, None, 0, path):
        raise OSError("Không tìm thấy thư mục Startup.")
    return Path(path.value)/"Kenamic.lnk"


def owned_link(root, link):
    if not link.is_file() or link.is_symlink():
        return False
    import comtypes.client as cc
    from comtypes.shelllink import ShellLink, IShellLinkW
    from comtypes.persist import IPersistFile
    obj = cc.CreateObject(ShellLink, interface=IShellLinkW)
    obj.QueryInterface(IPersistFile).Load(str(link), 0)
    script = f'"{root / "island.py"}"'.casefold()
    return (Path(obj.GetPath(0)).name.lower() == "pythonw.exe"
            and obj.GetArguments().casefold() in (script, "-b " + script))


def approved(link):
    key = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\StartupFolder"
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(hive, key) as k:
                state, _ = winreg.QueryValueEx(k, link.name)
                if not state or state[0] not in (2, 6):
                    return False
        except FileNotFoundError:
            pass
    return True


def pythonw_for(root):
    bundled = root/"runtime/pythonw.exe"
    return bundled if bundled.is_file() else Path(sys.executable).with_name("pythonw.exe")


class LogonTask:
    def __init__(self, root):
        import comtypes.client as cc
        self.root = root
        self.service = cc.CreateObject("Schedule.Service", dynamic=True)
        self.service.Connect()
        self.folder = self.service.GetFolder("\\")
        self.user = self.service.ConnectedDomain + "\\" + self.service.ConnectedUser
        identity = f"{self.user}|{root}".casefold().encode("utf8")
        self.name = "Kenamic - " + hashlib.sha256(identity).hexdigest()[:16]
        self.args = f'-B "{root / "island.py"}"'

    def find(self):
        from comtypes import COMError
        try:
            task = self.folder.GetTask(self.name)
        except COMError:
            # IDispatch also reports a missing task as DISP_E_EXCEPTION.
            # Confirm absence before treating other RPC failures as "off".
            if any(t.Name == self.name for t in self.folder.GetTasks(1)):
                raise
            return None
        d = task.Definition
        if (d.RegistrationInfo.Source != SOURCE or d.Actions.Count != 1
                or d.Actions.Item(1).Type != 0 or d.Actions.Item(1).Arguments.casefold() != self.args.casefold()
                or Path(d.Actions.Item(1).WorkingDirectory) != self.root):
            raise ValueError("Tác vụ trùng tên không thuộc bản cài Kenamic này.")
        return task

    def enable(self, existing):
        exe = pythonw_for(self.root)
        if not exe.is_file() or not (self.root/"island.py").is_file():
            raise FileNotFoundError("Thiếu pythonw.exe hoặc island.py.")
        d = self.service.NewTask(0)
        d.RegistrationInfo.Source = SOURCE
        d.RegistrationInfo.Description = "Mở Kenamic khi đăng nhập Windows. Tắt trong menu Kenamic → Mở cùng Windows."
        d.Principal.UserId = self.user
        d.Principal.LogonType = INTERACTIVE_TOKEN
        d.Principal.RunLevel = 0
        trigger = d.Triggers.Create(LOGON_TRIGGER)
        trigger.UserId = self.user
        trigger.Delay = "PT3S"
        d.Settings.ExecutionTimeLimit = "PT0S"
        d.Settings.MultipleInstances = 2  # IgnoreNew
        d.Settings.DisallowStartIfOnBatteries = False
        d.Settings.StopIfGoingOnBatteries = False
        action = d.Actions.Create(0)
        action.Path = str(exe)
        action.Arguments = self.args
        action.WorkingDirectory = str(self.root)
        self.folder.RegisterTaskDefinition(self.name, d, UPDATE if existing else CREATE,
                                           self.user, None, INTERACTIVE_TOKEN, None)
        task = self.find()
        if (not task or not task.Enabled or Path(task.Definition.Actions.Item(1).Path) != exe
                or not task.Definition.Triggers.Item(1).Enabled):
            raise OSError("Không xác nhận được tác vụ Kenamic.")


def enabled(root):
    link = startup_link()
    try:
        task = LogonTask(root).find()
        if task:
            return bool(task.Enabled and task.Definition.Triggers.Item(1).Enabled)
    except Exception:
        LOG.warning("Cannot read Kenamic logon task", exc_info=True)
    return owned_link(root, link) and approved(link)


def configure(root, on, link=None):
    link = link or startup_link()
    scheduler = LogonTask(root)
    task = scheduler.find()
    if on:
        scheduler.enable(task)
    elif task:
        scheduler.folder.DeleteTask(scheduler.name, 0)
    if owned_link(root, link):
        link.unlink()


def migrate(root):
    try:
        link = startup_link()
        if not owned_link(root, link) or not approved(link):
            return
        scheduler = LogonTask(root)
        task = scheduler.find()
        if not task or (task.Enabled and task.Definition.Triggers.Item(1).Enabled):
            scheduler.enable(task)  # Refresh the interpreter path on install-type changes.
        link.unlink()
        LOG.info("Migrated Kenamic Startup shortcut to Task Scheduler")
    except Exception:
        LOG.warning("Cannot migrate Kenamic Startup shortcut", exc_info=True)


def install(root, fresh):
    """Command-line installers preserve the previous opt-out on reinstall."""
    if fresh or enabled(root):
        configure(root, True)
    else:
        migrate(root)


if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    sys.path.insert(0, str(root/".deps"))
    install(root, sys.argv[1:] == ["--fresh"])
