#ifndef AppSource
  #error Specify AppSource
#endif
#define AppRuntime "{app}\runtime\pythonw.exe"
#define AppScript "{app}\island.py"

[Setup]
AppId={{40B932F2-264F-4A30-8861-7663CE7F8D3D}
AppName=Kenamic
AppVersion=1.4.0
AppVerName=Kenamic 1.4.0
VersionInfoDescription=Kenamic - Bốn mùa Hà Nội
VersionInfoProductName=Kenamic
VersionInfoVersion=1.4.0.0
VersionInfoProductVersion=1.4.0.0
VersionInfoProductTextVersion=1.4.0.0
DefaultDirName={localappdata}\Programs\Kenamic
DisableWelcomePage=no
DisableDirPage=no
DisableReadyPage=no
DisableProgramGroupPage=yes
UsePreviousAppDir=yes
PrivilegesRequired=lowest
MinVersion=10.0.22000
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
AppMutex=Local\KenamicIslandPlayer_V1,Local\HeiuNGIslandPlayer_V1
SetupMutex=Local\KenamicSetup_V1
SetupIconFile={#AppSource}\Kenamic.ico
UninstallDisplayIcon={app}\Kenamic.ico
WizardImageFile=wizard-sidebar.bmp
WizardSmallImageFile=wizard-small.bmp
WizardImageStretch=yes
OutputDir=..\dist
OutputBaseFilename=Kenamic-Setup
Compression=lzma2/normal
SolidCompression=yes
WizardStyle=modern
CloseApplications=no
RestartApplications=no
UsePreviousTasks=yes
InfoBeforeFile={#AppSource}\licenses\PRIVACY.md
UninstallDisplayName=Kenamic

[Languages]
Name: "vietnamese"; MessagesFile: "Vietnamese.isl"

[Tasks]
Name: "autostart"; Description: "Tự mở khi đăng nhập Windows"; GroupDescription: "Khởi động:"
Name: "clipboard"; Description: "Bật lưu tối đa 20 bản sao trong RAM trong 30 phút"; GroupDescription: "Lịch sử Clipboard (bỏ trống để giữ cài đặt hiện tại):"; Flags: unchecked checkedonce
Name: "offline"; Description: "Tắt kiểm tra cập nhật nền và định vị IQAir"; GroupDescription: "Quyền riêng tư:"; Flags: unchecked checkedonce

[Dirs]
Name: "{app}\lyrics"

[Files]
Source: "{#AppSource}\*"; DestDir: "{app}"; Excludes: "installer.py,verify.py,*.pyc,__pycache__,preferences.ini,*.log,*.lnk,*.cmd,*.ps1,HUONG-DAN.txt"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "HUONG-DAN-EXE.txt"; DestDir: "{app}"; DestName: "HUONG-DAN.txt"; Flags: ignoreversion
Source: "{#AppSource}\defaults.ini"; DestDir: "{app}"; DestName: "preferences.ini"; Flags: onlyifdoesntexist uninsneveruninstall

[INI]
; defaults.ini sets history=false on first install. Only an explicit opt-in overrides it.
Filename: "{app}\preferences.ini"; Section: "General"; Key: "history"; String: "true"; Tasks: clipboard
Filename: "{app}\preferences.ini"; Section: "General"; Key: "checkUpdates"; String: "false"; Tasks: offline
Filename: "{app}\preferences.ini"; Section: "General"; Key: "location_consent"; String: "deny"; Tasks: offline

[Icons]
Name: "{app}\Kenamic"; Filename: "{#AppRuntime}"; Parameters: "-B ""{#AppScript}"""; WorkingDir: "{app}"; IconFilename: "{app}\Kenamic.ico"
Name: "{userprograms}\Kenamic"; Filename: "{#AppRuntime}"; Parameters: "-B ""{#AppScript}"""; WorkingDir: "{app}"; IconFilename: "{app}\Kenamic.ico"
Name: "{userstartup}\Kenamic"; Filename: "{#AppRuntime}"; Parameters: "-B ""{#AppScript}"""; WorkingDir: "{app}"; IconFilename: "{app}\Kenamic.ico"; Tasks: autostart

[UninstallDelete]
Type: files; Name: "{userdesktop}\Kenamic.lnk"

[Run]
Filename: "{#AppRuntime}"; Parameters: "-B ""{#AppScript}"""; WorkingDir: "{app}"; Flags: nowait postinstall skipifsilent; Description: "Chạy Kenamic ngay"
Filename: "{#AppRuntime}"; Parameters: "-B ""{#AppScript}"""; WorkingDir: "{app}"; Flags: nowait; Check: LaunchSilent

[Code]
var
  DesktopCheck: TNewCheckBox;

procedure RequireInstalledFile(const Name: String);
var
  FullPath: String;
begin
  FullPath := ExpandConstant('{app}\') + Name;
  if not FileExists(FullPath) then
    RaiseException('Cài đặt chưa đầy đủ. Thiếu tệp ' + FullPath);
end;

function CanWriteToDir(Dir: String): Boolean;
var
  Probe, ParentDir, TestFile: String;
begin
  Result := False;
  Probe := RemoveBackslashUnlessRoot(ExpandConstant(Dir));
  while (Length(Probe) > 3) and (not DirExists(Probe)) do begin
    ParentDir := ExtractFileDir(Probe);
    if ParentDir = Probe then
      Break;
    Probe := ParentDir;
  end;
  if not DirExists(Probe) then
    Exit;
  TestFile := AddBackslash(Probe) + '.kenamic_write_test';
  if SaveStringToFile(TestFile, 'ok', False) then begin
    DeleteFile(TestFile);
    Result := True;
  end;
end;

function InitializeSetup(): Boolean;
begin
  Result := ExpandConstant('{param:CHECKONLY|0}') <> '1';
end;

function LaunchSilent(): Boolean;
begin
  Result := WizardSilent and (ExpandConstant('{param:NOLAUNCH|0}') <> '1');
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if (CurPageID = wpFinished) and not WizardSilent and
     WizardForm.RunList.Visible and (DesktopCheck = nil) then begin
    { Inno treats every RunList item as a [Run] entry. Keep Desktop separate. }
    WizardForm.RunList.Height := WizardForm.RunList.MinItemHeight + ScaleY(4);
    DesktopCheck := TNewCheckBox.Create(WizardForm);
    DesktopCheck.Parent := WizardForm.FinishedPage;
    DesktopCheck.Left := WizardForm.RunList.Left;
    DesktopCheck.Top := WizardForm.RunList.Top + WizardForm.RunList.Height;
    DesktopCheck.Width := WizardForm.RunList.Width;
    DesktopCheck.Height := WizardForm.RunList.MinItemHeight;
    DesktopCheck.Caption := 'Tạo lối tắt Kenamic trên Desktop';
    DesktopCheck.Checked := True;
  end;
end;

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  if CurPageID = wpSelectDir then begin
    if not CanWriteToDir(WizardDirValue) then begin
      MsgBox(
        'Không có quyền ghi vào thư mục đã chọn.' + #13#10 + #13#10 +
        'Vì bộ cài chạy không cần quyền quản trị (Administrator), hãy chọn thư mục cá nhân có quyền ghi (ví dụ: D:\Kenamic hoặc thư mục mặc định).',
        mbError,
        MB_OK
      );
      Result := False;
      Exit;
    end;
  end else if CurPageID = wpFinished then begin
    if (DesktopCheck <> nil) and DesktopCheck.Checked then begin
      CreateShellLink(
        ExpandConstant('{userdesktop}\Kenamic.lnk'),
        'Kenamic',
        ExpandConstant('{#AppRuntime}'),
        ExpandConstant('-B "{#AppScript}"'),
        ExpandConstant('{app}'),
        ExpandConstant('{app}\Kenamic.ico'),
        0,
        SW_SHOWNORMAL
      );
    end;
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then begin
    RequireInstalledFile('Kenamic.exe');
    RequireInstalledFile('runtime\pythonw.exe');
    RequireInstalledFile('island.py');
    RequireInstalledFile('logo.png');
    RequireInstalledFile('cover.png');
    RequireInstalledFile('.deps\PySide6\plugins\platforms\qwindows.dll');
    WizardForm.FinishedLabel.Caption := 'Đã cài Kenamic tại ' + ExpandConstant('{app}') + '. Chọn các tùy chọn bên dưới rồi bấm Hoàn tất.';
  end;
end;
