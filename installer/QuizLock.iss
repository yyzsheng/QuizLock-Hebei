#ifndef MyAppVersion
  #define MyAppVersion "0.4.0"
#endif

[Setup]
AppId={{B91822D0-02A8-49E7-A7BA-2826BA7A2FC8}
AppName=QuizLock 学习闯关版
AppVersion={#MyAppVersion}
AppPublisher=QuizLock 河北初中社区版
DefaultDirName={autopf}\QuizLock学习闯关版
DefaultGroupName=QuizLock 学习闯关版
LicenseFile=..\LICENSE
InfoBeforeFile=DISCLAIMER.txt
DisableDirPage=no
DisableProgramGroupPage=yes
OutputDir=..\dist
OutputBaseFilename=QuizLock-Hebei-Setup-{#MyAppVersion}
Compression=lzma
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "chinesesimp"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "快捷方式："; Flags: checkedonce

[Files]
Source: "..\dist\QuizLock-Hebei.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\QuizLock 学习闯关版"; Filename: "{app}\QuizLock-Hebei.exe"
Name: "{autodesktop}\QuizLock 学习闯关版"; Filename: "{app}\QuizLock-Hebei.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\QuizLock-Hebei.exe"; Description: "启动 QuizLock 学习闯关版"; Flags: nowait postinstall skipifsilent
