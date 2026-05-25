[Setup]
AppName=Disparador de Promocoes
AppVersion=1.0
AppPublisher=Natan
AppPublisherURL=https://natan.com.br
DefaultDirName={autopf}\DisparadorDePromocoes
DefaultGroupName=Disparador de Promocoes
OutputDir=.\InstaladorFinal
OutputBaseFilename=Instalador_Disparador_Promocoes
Compression=lzma
SolidCompression=yes
SetupIconFile=assets\icon.ico
UninstallDisplayIcon={app}\DisparadorDePromocoes.exe
PrivilegesRequired=lowest

[Files]
Source: "dist\DisparadorDePromocoes.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "assets\MicrosoftEdgeWebview2Setup.exe"; DestDir: "{tmp}"; Flags: deleteafterinstall
Source: "wa_sender\*"; DestDir: "{app}\wa_sender"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "runtime\*"; DestDir: "{app}\runtime"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autodesktop}\Disparador de Promocoes"; Filename: "{app}\DisparadorDePromocoes.exe"
Name: "{userprograms}\Disparador de Promocoes\Disparador de Promocoes"; Filename: "{app}\DisparadorDePromocoes.exe"
Name: "{userprograms}\Disparador de Promocoes\Desinstalar"; Filename: "{uninstallexe}"

[Run]
Filename: "{tmp}\MicrosoftEdgeWebview2Setup.exe"; Parameters: "/silent /install"; StatusMsg: "Instalando Microsoft Edge WebView2 Runtime..."; Flags: waituntilterminated
Filename: "{app}\DisparadorDePromocoes.exe"; Description: "Lancar o Disparador de Promocoes"; Flags: nowait postinstall skipifsilent
