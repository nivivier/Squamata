"""Construit l'application autonome de Squama pour le système actuel.

Usage (Python 3.10 ou plus récent) :
    pip install -r requirements.txt pyinstaller==6.22.3
    python build.py

Résultat dans dist/ :
  - Windows : dist/Squama/Squama.exe (+ dossier _internal)
  - macOS   : dist/Squama.app
  - Linux   : dist/Squama/Squama (+ dossier _internal)

PyInstaller ne sait pas compiler pour un autre système : il faut lancer ce
script sur chaque système (c'est ce que fait .github/workflows/build.yml).

AJOUTER UN MODULE EXTERNE (par exemple pygame) :
  1. pip install pygame
  2. ajouter "pygame" à MODULES_SUPPLEMENTAIRES ci-dessous
  3. relancer python build.py
"""

import importlib.util
import os
import subprocess
import sys

MODULES_SUPPLEMENTAIRES = []  # ex. ["pygame", "numpy"]

# Modules standards inutiles pour les élèves (tests, outils de développement...).
EXCLUS = {
    "test", "idlelib", "ensurepip", "lib2to3", "pydoc_data", "turtledemo", "venv",
    "tkinter.test", "unittest.test", "ctypes.test", "sqlite3.test",
    "antigravity", "this", "__phello__", "_pyrepl",
}


def options_modules_standards():
    """Inclut toute la bibliothèque standard : l'élève peut importer n'importe quel module."""
    if not hasattr(sys, "stdlib_module_names"):
        sys.exit("Il faut Python 3.10 ou plus récent pour construire Squama.")
    options = []
    for nom in sorted(sys.stdlib_module_names):
        if nom in EXCLUS or nom.startswith("_"):
            continue
        try:
            spec = importlib.util.find_spec(nom)
        except (ImportError, ValueError):
            continue
        if spec is None:
            continue  # module propre à un autre système (ex. winreg sous Linux)
        if spec.submodule_search_locations is not None:
            options += ["--collect-submodules", nom]
        else:
            options += ["--hidden-import", nom]
    for nom in EXCLUS:
        options += ["--exclude-module", nom]
    return options


def completer_info_plist_mac(app):
    """macOS : complète la description de l'application (Info.plist).

    - Elle se déclare en français. Sans cela, macOS affiche en anglais ce qui vient du
      système : menu du clic droit (Cut, Copy, Paste), fenêtres Ouvrir et Enregistrer…
    - Elle sait ouvrir les programmes Python. Sans cela, le Finder refuse de lui donner
      un .py (« Squama ne peut pas ouvrir les fichiers au format Script Python ») et
      on ne peut pas glisser un .py sur son icône.
    - Elle porte son numéro de version (Finder > Lire les informations), au lieu de 0.0.0.
    """
    import plistlib

    from squama import VERSION

    chemin = os.path.join(app, "Contents", "Info.plist")
    with open(chemin, "rb") as f:
        infos = plistlib.load(f)
    infos["CFBundleShortVersionString"] = VERSION
    infos["CFBundleVersion"] = VERSION
    infos["CFBundleDevelopmentRegion"] = "fr"
    infos["CFBundleLocalizations"] = ["fr"]
    infos["CFBundleDocumentTypes"] = [{
        "CFBundleTypeName": "Programme Python",
        "CFBundleTypeRole": "Editor",
        "LSHandlerRank": "Alternate",  # proposée pour les .py, sans s'imposer comme application par défaut
        "LSItemContentTypes": ["public.python-script"],
    }]
    with open(chemin, "wb") as f:
        plistlib.dump(infos, f)
    # Info.plist a changé : il faut signer à nouveau (signature locale, comme PyInstaller).
    subprocess.run(["codesign", "--force", "--deep", "--sign", "-", app], check=True)


# Windows : .NET Framework (utilisé par pywebview via pythonnet) refuse de charger
# Python.Runtime.dll quand l'application est sur un lecteur réseau (fréquent dans les
# établissements) ou vient d'un zip téléchargé et non « débloqué ». Erreur obtenue :
# « Failed to resolve Python.Runtime.Loader.Initialize ». Ce fichier, lu par .NET au
# démarrage de Squama.exe, l'autorise pour les DLL de l'application.
CONFIG_DOTNET = """<?xml version="1.0" encoding="utf-8"?>
<configuration>
  <runtime>
    <loadFromRemoteSources enabled="true"/>
  </runtime>
</configuration>
"""


def config_dotnet_windows(dossier):
    with open(os.path.join(dossier, "Squama.exe.config"), "w", encoding="utf-8") as f:
        f.write(CONFIG_DOTNET)


def precalculer_modules():
    """Contenu des modules pour l'auto-complétion, calculé une fois pour toutes (voir interface.py)."""
    import json

    from squama.interface import calculer_contenu_modules

    chemin = os.path.join("build", "modules.json")
    os.makedirs("build", exist_ok=True)
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump({"python": sys.version.split()[0], "modules": calculer_contenu_modules()}, f)
    return chemin


def main():
    modules = precalculer_modules()
    commande = [
        sys.executable, "-m", "PyInstaller", "main.py",
        "--name", "Squama",
        "--windowed",          # pas de fenêtre de terminal
        "--onedir",            # démarrage rapide à chaque exécution (F5)
        "--noconfirm", "--clean",
        "--osx-bundle-identifier", "fr.squama.editeur",
        # icône de l'application (générée par outils/icones.py)
        "--icon", os.path.join("squama", "ressources",
                               {"darwin": "icone.icns", "win32": "icone.ico"}.get(sys.platform, "icone.png")),
        "--add-data", os.path.join("squama", "ressources") + os.pathsep + os.path.join("squama", "ressources"),
        # l'interface (HTML, CSS, JS, CodeMirror, polices)
        "--add-data", os.path.join("squama", "ui") + os.pathsep + os.path.join("squama", "ui"),
        "--add-data", modules + os.pathsep + "squama",
        "--collect-all", "webview",
    ]
    commande += options_modules_standards()
    for nom in MODULES_SUPPLEMENTAIRES:
        commande += ["--collect-all", nom]
    print("Construction de Squama…")
    subprocess.run(commande, check=True)
    if sys.platform == "darwin":
        completer_info_plist_mac(os.path.join("dist", "Squama.app"))
    elif sys.platform == "win32":
        config_dotnet_windows(os.path.join("dist", "Squama"))
    print("Terminé : voir le dossier dist/")


if __name__ == "__main__":
    main()
