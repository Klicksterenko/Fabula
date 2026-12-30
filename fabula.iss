; Собирается так: ISCC /DAppVersion=1.1.0 fabula.iss
[Setup]
AppId={{7B0E2C51-9D4A-4F0B-A6C3-2F8E5D1A9C47}
AppName=Fabula
AppVersion={#AppVersion}
DefaultDirName={localappdata}\Programs\Fabula
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
OutputDir=dist
OutputBaseFilename=FabulaSetup
SetupIconFile=public\theater.ico
CloseApplications=yes

[InstallDelete]
; убираем библиотеки прошлой версии
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "dist\Fabula\*"; DestDir: "{app}"; Excludes: "settings_prompts.json"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{userprograms}\Fabula"; Filename: "{app}\Fabula.exe"
Name: "{userdesktop}\Fabula"; Filename: "{app}\Fabula.exe"

[Run]
; без skipifsilent: после тихого обновления приложение запустится само
Filename: "{app}\Fabula.exe"; Flags: nowait
