using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Windows.Forms;

[assembly: AssemblyTitle("HeiuNG")]
[assembly: AssemblyProduct("HeiuNG")]
[assembly: AssemblyDescription("HeiuNG - Bốn mùa Hà Nội")]
[assembly: AssemblyVersion("1.1.0.0")]
[assembly: AssemblyFileVersion("1.1.0.0")]

internal static class HeiuNG {
    [STAThread]
    static int Main(string[] args) {
        string dir = AppDomain.CurrentDomain.BaseDirectory;
        string runtime = Path.Combine(dir, @"runtime\pythonw.exe");
        string entry = Path.Combine(dir, "island.py");
        try {
            if (!File.Exists(runtime) || !File.Exists(entry))
                throw new FileNotFoundException("Thiếu thành phần ứng dụng. Hãy chạy lại HeiuNG-Setup.exe.");
            if (args.Length == 1 && args[0] == "--check") return 0;
            ProcessStartInfo info = new ProcessStartInfo(runtime, "-B \"" + entry + "\"");
            info.WorkingDirectory = dir;
            info.UseShellExecute = false;
            using (Process proc = Process.Start(info)) {
                if (proc.WaitForExit(2000) && proc.ExitCode != 0)
                    throw new Exception("Ứng dụng không mở được. Kiểm tra HeiuNG.log trong thư mục cài đặt.");
            }
            return 0;
        } catch (Exception e) {
            MessageBox.Show(e.Message,"HeiuNG",MessageBoxButtons.OK,MessageBoxIcon.Error);
            return 1;
        }
    }
}
