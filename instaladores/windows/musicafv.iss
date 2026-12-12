; Instalador de MusicaFV para Windows (Inno Setup 6)
; Compilar:  ISCC.exe /DVersion=1.6.0 musicafv.iss
#ifndef Version
  #define Version "0.0.0"
#endif
#define Raiz "..\.."

[Setup]
AppId={{6B1C7E52-3A57-4C1F-9E0B-7D1F2C9A5F10}
AppName=MusicaFV
AppVersion={#Version}
AppPublisher=LCk1ng
AppPublisherURL=https://github.com/LCk1ng/mi-musica
DefaultDirName={localappdata}\MusicaFV
DisableDirPage=yes
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir={#Raiz}\dist
OutputBaseFilename=MusicaFV-Windows-Instalador
SetupIconFile={#Raiz}\musicafv.ico
UninstallDisplayIcon={app}\musicafv.ico
WizardStyle=modern
Compression=lzma2
SolidCompression=yes

[Languages]
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "escritorio"; Description: "Crear un acceso directo en el escritorio"

[Files]
Source: "{#Raiz}\app.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Raiz}\server.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Raiz}\importar.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Raiz}\actualizador.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Raiz}\voz.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Raiz}\actualizar.json"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Raiz}\version.json"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Raiz}\requirements.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Raiz}\icono.ico"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Raiz}\musicafv.ico"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Raiz}\LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Raiz}\static\*"; DestDir: "{app}\static"; Flags: ignoreversion recursesubdirs
Source: "uv.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "preparar.cmd"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{userprograms}\MusicaFV"; Filename: "{app}\.venv\Scripts\pythonw.exe"; Parameters: """{app}\app.py"""; WorkingDir: "{app}"; IconFilename: "{app}\musicafv.ico"
Name: "{userdesktop}\MusicaFV"; Filename: "{app}\.venv\Scripts\pythonw.exe"; Parameters: """{app}\app.py"""; WorkingDir: "{app}"; IconFilename: "{app}\musicafv.ico"; Tasks: escritorio

[Run]
Filename: "{app}\preparar.cmd"; StatusMsg: "Instalando el motor de MusicaFV (puede tardar unos minutos, necesita internet)..."; Flags: runhidden waituntilterminated
Filename: "{app}\.venv\Scripts\pythonw.exe"; Parameters: """{app}\app.py"""; WorkingDir: "{app}"; Description: "Abrir MusicaFV"; Flags: postinstall nowait skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}"

[Code]
procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
    if not FileExists(ExpandConstant('{app}\.venv\Scripts\pythonw.exe')) then
      MsgBox('No se pudo instalar el motor de MusicaFV. Revisa tu conexion a internet y vuelve a abrir el instalador.', mbError, MB_OK);
end;
