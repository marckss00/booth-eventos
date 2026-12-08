; Inno Setup: genera BoothEventos-Setup-<version>.exe
; Se instala por usuario (sin pedir permisos de administrador) en %LOCALAPPDATA%\Programs\BoothEventos
#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{7C2B6E1A-5F3D-4B8E-9A41-B0074E1F2026}
AppName=Booth Eventos
AppVersion={#AppVersion}
AppPublisher=Marcos Fotografía & Video
DefaultDirName={localappdata}\Programs\BoothEventos
DefaultGroupName=Booth Eventos
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=Output
OutputBaseFilename=BoothEventos-Setup-{#AppVersion}
SetupIconFile=assets\booth.ico
UninstallDisplayIcon={app}\BoothEventos.exe
Compression=lzma2
SolidCompression=yes
CloseApplications=yes
RestartApplications=no
WizardStyle=modern

[Languages]
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "Crear acceso directo en el escritorio"; GroupDescription: "Accesos directos:"

[Files]
Source: "dist\BoothEventos\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Booth Eventos"; Filename: "{app}\BoothEventos.exe"
Name: "{autodesktop}\Booth Eventos"; Filename: "{app}\BoothEventos.exe"; Tasks: desktopicon

[Run]
; instalación normal: opción de abrir al terminar
Filename: "{app}\BoothEventos.exe"; Description: "Abrir Booth Eventos"; Flags: nowait postinstall skipifsilent
; actualización desde la app (silenciosa): vuelve a abrirla sola
Filename: "{app}\BoothEventos.exe"; Flags: nowait; Check: WizardSilent
