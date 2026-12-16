; Installateur Windows de Squama (Inno Setup 6).
; Construit par GitHub Actions après build.py, depuis la racine du dépôt :
;   iscc /DVersion=0.4.6 outils\installateur_windows.iss
; Résultat : dist\Squama-windows-installation.exe
;
; - Par défaut, installation pour l'utilisateur seul (AppData\Local\Programs\Squama) :
;   pas besoin de droits administrateur, utile sur les postes d'élèves. Un administrateur
;   peut choisir « pour tous les utilisateurs » (Program Files).
; - Installation silencieuse pour les services informatiques :
;   Squama-windows-installation.exe /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /ALLUSERS
; - Une nouvelle version s'installe par-dessus l'ancienne (même AppId), sans désinstaller.
; - L'installateur n'est pas signé : SmartScreen avertit une fois, au lancement de l'installateur.

#ifndef Version
  #define Version "0.0.0"
#endif

[Setup]
; Ne jamais changer cet identifiant : c'est lui qui relie les versions entre elles.
AppId={{6F1C2B7E-5A3D-4E8F-9B21-7C4D0E9A1F53}
AppName=Squama
AppVersion={#Version}
AppVerName=Squama {#Version}
AppPublisher=Squama
AppPublisherURL=https://squama.app/
AppSupportURL=https://github.com/nivivier/squama/issues
AppUpdatesURL=https://squama.app/#telechargements
VersionInfoVersion={#Version}
DefaultDirName={autopf}\Squama
DefaultGroupName=Squama
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog commandline
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
SourceDir=..
OutputDir=dist
OutputBaseFilename=Squama-windows-installation
SetupIconFile=squama\ressources\icone.ico
UninstallDisplayIcon={app}\Squama.exe
UninstallDisplayName=Squama
WizardStyle=modern
Compression=lzma2/max
SolidCompression=yes
; Ferme Squama s'il est ouvert pendant une mise à jour ou une désinstallation.
CloseApplications=yes
RestartApplications=no
; Prévient l'Explorateur quand l'association des fichiers .py change.
ChangesAssociations=yes

[Languages]
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"

[Tasks]
Name: "bureau"; Description: "Créer un raccourci sur le Bureau"; Flags: unchecked
Name: "fichierspy"; Description: "Proposer Squama pour ouvrir les fichiers .py (menu « Ouvrir avec »)"

[Files]
Source: "dist\Squama\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[InstallDelete]
; Une mise à jour remplace entièrement le dossier _internal (évite les fichiers d'une ancienne version).
Type: filesandordirs; Name: "{app}\_internal"

[Icons]
Name: "{autoprograms}\Squama"; Filename: "{app}\Squama.exe"
Name: "{autodesktop}\Squama"; Filename: "{app}\Squama.exe"; Tasks: bureau

[Registry]
; Squama apparaît dans « Ouvrir avec » pour les .py, sans devenir l'application par défaut
; (comme sur Mac). HKA = utilisateur courant, ou toute la machine si installation pour tous.
Root: HKA; Subkey: "Software\Classes\Squama.py"; ValueType: string; ValueData: "Programme Python"; Flags: uninsdeletekey; Tasks: fichierspy
Root: HKA; Subkey: "Software\Classes\Squama.py\DefaultIcon"; ValueType: string; ValueData: "{app}\_internal\squama\ressources\fichier.ico"; Tasks: fichierspy
Root: HKA; Subkey: "Software\Classes\Squama.py\shell\open\command"; ValueType: string; ValueData: """{app}\Squama.exe"" ""%1"""; Tasks: fichierspy
Root: HKA; Subkey: "Software\Classes\.py\OpenWithProgids"; ValueType: string; ValueName: "Squama.py"; ValueData: ""; Flags: uninsdeletevalue; Tasks: fichierspy
Root: HKA; Subkey: "Software\Classes\Applications\Squama.exe\SupportedTypes"; ValueType: string; ValueName: ".py"; ValueData: ""; Flags: uninsdeletekey; Tasks: fichierspy

[Run]
Filename: "{app}\Squama.exe"; Description: "Lancer Squama"; Flags: nowait postinstall skipifsilent
