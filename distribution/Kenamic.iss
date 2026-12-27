#ifndef AppSource
  #error Specify AppSource
#endif
[Setup]
AppId={{40B932F2-264F-4A30-8861-7663CE7F8D3D}
AppName=Kenamic
AppVersion=1.2.1
AppVerName=Kenamic 1.2.1
VersionInfoDescription=Kenamic - Bốn mùa Hà Nội
VersionInfoProductName=Kenamic
VersionInfoVersion=1.2.1.0
DefaultDirName={localappdata}\Programs\Kenamic
DisableDirPage=yes
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
MinVersion=10.0.22000
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
AppMutex=Local\KenamicIslandPlayer_V1
SetupIconFile={#AppSource}\Kenamic.ico
UninstallDisplayIcon={app}\Kenamic.ico
OutputDir=..\dist
OutputBaseFilename=Kenamic-Setup
Compression=lzma2/normal
SolidCompression=yes
WizardStyle=modern
DisableReadyPage=yes
CloseApplications=no
RestartApplications=no
UsePreviousTasks=yes
UninstallDisplayName=Kenamic
[Messages]
SetupWindowTitle=Cài đặt %1
ButtonBack=Quay lại
ButtonNext=Tiếp tục
ButtonInstall=Cài đặt
ButtonFinish=Hoàn tất
ButtonCancel=Hủy
ButtonYes=Có
ButtonNo=Không
WizardSelectTasks=Kenamic  ·  Bốn mùa Hà Nội
SelectTasksDesc=Tùy chọn cài đặt
SelectTasksLabel2=Cài ngoại tuyến cho tài khoản Windows hiện tại. Chọn các tùy chỉnh rồi bấm Cài đặt.
WizardInstalling=Đang cài đặt Kenamic
InstallingLabel=Đang sao chép ứng dụng và môi trường chạy. Vui lòng chờ.
FinishedHeadingLabel=Kenamic đã sẵn sàng
FinishedLabel=Chọn Mở Kenamic ngay và bấm Hoàn tất. Bạn cũng có thể mở Kenamic từ Start hoặc xem thư mục cài đặt bên dưới.
ClickFinish=Bấm Hoàn tất để đóng trình cài đặt.
[Tasks]
Name: "autostart"; Description: "Tự mở khi đăng nhập Windows"; GroupDescription: "Khởi động"
Name: "desktopicon"; Description: "Tạo lối tắt trên màn hình nền"
Name: "clipboard"; Description: "Lưu tối đa 20 bản sao mới trong RAM trong 30 phút"; GroupDescription: "Lịch sử Clipboard"; Flags: unchecked
[Dirs]
Name: "{app}\lyrics"
[Files]
Source: "{#AppSource}\*"; DestDir: "{app}"; Excludes: "installer.py,verify.py,*.pyc,__pycache__,preferences.ini,*.log,*.lnk,*.cmd,*.ps1,HUONG-DAN.txt"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "HUONG-DAN-EXE.txt"; DestDir: "{app}"; DestName: "HUONG-DAN.txt"; Flags: ignoreversion
Source: "{#AppSource}\defaults.ini"; DestDir: "{app}"; DestName: "preferences.ini"; Flags: onlyifdoesntexist uninsneveruninstall
[Icons]
Name: "{app}\Kenamic"; Filename: "{app}\Kenamic.exe"; WorkingDir: "{app}"; IconFilename: "{app}\Kenamic.ico"
Name: "{userprograms}\Kenamic"; Filename: "{app}\Kenamic.exe"; WorkingDir: "{app}"; IconFilename: "{app}\Kenamic.ico"
Name: "{userdesktop}\Kenamic"; Filename: "{app}\Kenamic.exe"; WorkingDir: "{app}"; IconFilename: "{app}\Kenamic.ico"; Tasks: desktopicon
Name: "{userstartup}\Kenamic"; Filename: "{app}\Kenamic.exe"; WorkingDir: "{app}"; IconFilename: "{app}\Kenamic.ico"; Tasks: autostart
[Run]
Filename: "{app}\Kenamic.exe"; WorkingDir: "{app}"; Flags: nowait postinstall skipifsilent; Description: "Mở Kenamic ngay"
Filename: "{app}\Kenamic.exe"; WorkingDir: "{app}"; Flags: nowait; Check: WizardSilent
Filename: "{win}\explorer.exe"; Parameters: """{app}"""; Flags: postinstall unchecked nowait skipifsilent; Description: "Mở thư mục cài đặt Kenamic"
Filename: "{win}\explorer.exe"; Parameters: """{app}\extension"""; Description: "Mở thư mục tiện ích phụ đề cho Chrome hoặc Cốc Cốc"; Flags: postinstall unchecked nowait skipifsilent
[Code]
procedure RequireInstalledFile(const Name: String);
var
  FullPath: String;
begin
  FullPath := ExpandConstant('{app}\') + Name;
  if not FileExists(FullPath) then
    RaiseException('Cài đặt chưa đầy đủ. Thiếu tệp ' + FullPath);
end;

function InitializeSetup(): Boolean;
begin
  Result := ExpandConstant('{param:CHECKONLY|0}') <> '1';
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Path: String;
begin
  if CurStep = ssPostInstall then begin
    RequireInstalledFile('Kenamic.exe');
    RequireInstalledFile('runtime\pythonw.exe');
    RequireInstalledFile('island.py');
    RequireInstalledFile('.deps\PySide6\plugins\platforms\qwindows.dll');
    WizardForm.FinishedLabel.Caption := 'Đã cài tại ' + ExpandConstant('{app}') + '. Chọn Mở Kenamic ngay và bấm Hoàn tất.';
    Path := ExpandConstant('{app}\preferences.ini');
    if WizardIsTaskSelected('clipboard') then
      SetIniString('General','history','true',Path)
    else
      SetIniString('General','history','false',Path);
  end;
end;
