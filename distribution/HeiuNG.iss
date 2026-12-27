#ifndef AppSource
  #error Specify AppSource
#endif
[Setup]
AppId={{40B932F2-264F-4A30-8861-7663CE7F8D3D}
AppName=HeiuNG
AppVersion=1.1.1
AppVerName=HeiuNG 1.1.1
VersionInfoDescription=HeiuNG - Bốn mùa Hà Nội
VersionInfoProductName=HeiuNG
VersionInfoVersion=1.1.1.0
DefaultDirName={localappdata}\Programs\HeiuNG
DisableDirPage=yes
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
MinVersion=10.0.22000
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
AppMutex=Local\HeiuNGIslandPlayer_V1
SetupIconFile={#AppSource}\HeiuNG.ico
UninstallDisplayIcon={app}\HeiuNG.ico
OutputDir=..\dist
OutputBaseFilename=HeiuNG-Setup
Compression=lzma2/normal
SolidCompression=yes
WizardStyle=modern
DisableReadyPage=yes
CloseApplications=no
RestartApplications=no
UsePreviousTasks=yes
UninstallDisplayName=HeiuNG
[Messages]
SetupWindowTitle=Cài đặt %1
ButtonBack=Quay lại
ButtonNext=Tiếp tục
ButtonInstall=Cài đặt
ButtonFinish=Hoàn tất
ButtonCancel=Hủy
ButtonYes=Có
ButtonNo=Không
WizardSelectTasks=HeiuNG  ·  Bốn mùa Hà Nội
SelectTasksDesc=Tùy chọn cài đặt
SelectTasksLabel2=Cài ngoại tuyến cho tài khoản Windows hiện tại. Chọn các tùy chỉnh rồi bấm Cài đặt.
WizardInstalling=Đang cài đặt HeiuNG
InstallingLabel=Đang sao chép ứng dụng và môi trường chạy. Vui lòng chờ.
FinishedHeadingLabel=HeiuNG đã sẵn sàng
FinishedLabel=Chọn Mở HeiuNG ngay và bấm Hoàn tất. Bạn cũng có thể mở HeiuNG từ Start hoặc xem thư mục cài đặt bên dưới.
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
Name: "{app}\HeiuNG"; Filename: "{app}\HeiuNG.exe"; WorkingDir: "{app}"; IconFilename: "{app}\HeiuNG.ico"
Name: "{userprograms}\HeiuNG"; Filename: "{app}\HeiuNG.exe"; WorkingDir: "{app}"; IconFilename: "{app}\HeiuNG.ico"
Name: "{userdesktop}\HeiuNG"; Filename: "{app}\HeiuNG.exe"; WorkingDir: "{app}"; IconFilename: "{app}\HeiuNG.ico"; Tasks: desktopicon
Name: "{userstartup}\HeiuNG"; Filename: "{app}\HeiuNG.exe"; WorkingDir: "{app}"; IconFilename: "{app}\HeiuNG.ico"; Tasks: autostart
[Run]
Filename: "{app}\HeiuNG.exe"; WorkingDir: "{app}"; Flags: nowait postinstall skipifsilent; Description: "Mở HeiuNG ngay"
Filename: "{app}\HeiuNG.exe"; WorkingDir: "{app}"; Flags: nowait; Check: WizardSilent
Filename: "{win}\explorer.exe"; Parameters: """{app}"""; Flags: postinstall unchecked nowait skipifsilent; Description: "Mở thư mục cài đặt HeiuNG"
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
    RequireInstalledFile('HeiuNG.exe');
    RequireInstalledFile('runtime\pythonw.exe');
    RequireInstalledFile('island.py');
    RequireInstalledFile('.deps\PySide6\plugins\platforms\qwindows.dll');
    WizardForm.FinishedLabel.Caption := 'Đã cài tại ' + ExpandConstant('{app}') + '. Chọn Mở HeiuNG ngay và bấm Hoàn tất.';
    Path := ExpandConstant('{app}\preferences.ini');
    if WizardIsTaskSelected('clipboard') then
      SetIniString('General','history','true',Path)
    else
      SetIniString('General','history','false',Path);
  end;
end;
