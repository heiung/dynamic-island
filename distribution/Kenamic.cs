using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Threading;
using System.Windows.Forms;

[assembly: AssemblyTitle("Kenamic")]
[assembly: AssemblyProduct("Kenamic")]
[assembly: AssemblyDescription("Kenamic - Bốn mùa Hà Nội")]
[assembly: AssemblyVersion("1.4.0.0")]
[assembly: AssemblyFileVersion("1.4.0.0")]

internal static class Kenamic {
    [STAThread]
    static int Main(string[] args) {
        string dir = AppDomain.CurrentDomain.BaseDirectory;
        string runtime = Path.Combine(dir, @"runtime\pythonw.exe");
        string entry = Path.Combine(dir, "island.py");
        try {
            foreach (string file in new [] {@"runtime\pythonw.exe", @"runtime\python314.dll",
                     @"runtime\python314._pth", @"runtime\Lib\encodings\__init__.py",
                     @".deps\PySide6\plugins\platforms\qwindows.dll", @"island.py"}) {
                if (!File.Exists(Path.Combine(dir, file)))
                    throw new FileNotFoundException("Thiếu " + file + ". Hãy chạy lại Kenamic-Setup.exe.");
            }
            if (args.Length == 1 && args[0] == "--check") return 0;
            bool isUpdateBoot = Array.IndexOf(args, "--update-result") >= 0;
            if (!isUpdateBoot) {
                Mutex existing;
                if (Mutex.TryOpenExisting(@"Local\KenamicIslandPlayer_V1", out existing)) {
                    existing.Dispose();
                    EventWaitHandle showEvt;
                    if (EventWaitHandle.TryOpenExisting(@"Local\KenamicIslandShow_V1", out showEvt)) {
                        showEvt.Set();
                        showEvt.Dispose();
                    }
                    return 0;
                }
                Mutex legacy;
                if (Mutex.TryOpenExisting(@"Local\HeiuNGIslandPlayer_V1", out legacy)) {
                    legacy.Dispose();
                    MessageBox.Show(
                        "Kenamic (hoặc bản HeiuNG cũ) đang chạy. Hãy thoát ứng dụng hiện tại trước khi mở bản mới.",
                        "Kenamic", MessageBoxButtons.OK, MessageBoxIcon.Information);
                    return 0;
                }
            }
            ProcessStartInfo info = new ProcessStartInfo(runtime, "-B \"" + entry + "\"");
            info.WorkingDirectory = dir;
            info.UseShellExecute = false;
            info.EnvironmentVariables["QT_QPA_PLATFORM_PLUGIN_PATH"] =
                Path.Combine(dir, @".deps\PySide6\plugins\platforms");
            info.EnvironmentVariables["QT_PLUGIN_PATH"] = Path.Combine(dir, @".deps\PySide6\plugins");
            using (Process proc = Process.Start(info)) {
                if (proc.WaitForExit(15000) && proc.ExitCode != 0 && proc.ExitCode != 76)
                    throw new Exception("Không thể mở Kenamic (0x" + proc.ExitCode.ToString("X8") +
                                        ").\nNhật ký: " + Path.Combine(dir,"Kenamic.log"));
            }
            return 0;
        } catch (Exception e) {
            MessageBox.Show(e.Message,"Kenamic",MessageBoxButtons.OK,MessageBoxIcon.Error);
            return 1;
        }
    }
}
