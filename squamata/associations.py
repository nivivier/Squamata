"""Windows : icône des fichiers .py ouverts avec Squamata.

Quand on choisit « Toujours ouvrir avec Squamata », Windows donne aux fichiers
.py l'icône de l'application. On lui indique ici une icône de fichier (une
feuille avec le logo dedans) : squamata/ressources/fichier.ico.

Tout est écrit pour l'utilisateur seulement (HKEY_CURRENT_USER) : pas besoin de
droits d'administrateur. Squamata apparaît aussi dans « Ouvrir avec » pour les .py.
Windows ne permet pas à un programme de se choisir lui-même comme application par
défaut : c'est toujours l'élève (ou l'enseignant) qui fait ce choix.

Seulement pour l'application construite (Squamata.exe), pas pour « python main.py ».
"""

import os
import sys

TYPE = "Squamata.fichier"   # identifiant du type de fichier pour Windows
EXE = "Squamata.exe"


def enregistrer():
    if sys.platform != "win32" or not getattr(sys, "frozen", False):
        return
    try:
        _enregistrer()
    except Exception:  # registre inaccessible (poste verrouillé…) : tant pis pour l'icône
        pass


def _enregistrer():
    import winreg

    exe = os.path.abspath(sys.executable)
    icone = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ressources", "fichier.ico")
    if not os.path.exists(icone):
        return
    commande = '"%s" "%%1"' % exe
    cles = {
        # Type de fichier « Programme Python (Squamata) » avec son icône.
        r"Software\Classes\%s" % TYPE: {"": "Programme Python"},
        r"Software\Classes\%s\DefaultIcon" % TYPE: {"": icone},
        r"Software\Classes\%s\shell\open\command" % TYPE: {"": commande},
        # Proposé dans « Ouvrir avec » pour les .py.
        r"Software\Classes\.py\OpenWithProgids": {TYPE: ""},
        # Si l'on a choisi Squamata.exe en le cherchant sur le disque, Windows passe par ici.
        r"Software\Classes\Applications\%s" % EXE: {"FriendlyAppName": "Squamata"},
        r"Software\Classes\Applications\%s\DefaultIcon" % EXE: {"": icone},
        r"Software\Classes\Applications\%s\SupportedTypes" % EXE: {".py": ""},
        r"Software\Classes\Applications\%s\shell\open\command" % EXE: {"": commande},
    }
    change = False
    for chemin, valeurs in cles.items():
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, chemin) as cle:
            for nom, valeur in valeurs.items():
                try:
                    actuelle = winreg.QueryValueEx(cle, nom)[0]
                except OSError:
                    actuelle = None
                if actuelle != valeur:
                    winreg.SetValueEx(cle, nom, 0, winreg.REG_SZ, valeur)
                    change = True
    if change:
        # Prévient l'Explorateur : les icônes sont mises à jour sans redémarrer.
        import ctypes

        SHCNE_ASSOCCHANGED, SHCNF_IDLIST = 0x08000000, 0
        ctypes.windll.shell32.SHChangeNotify(SHCNE_ASSOCCHANGED, SHCNF_IDLIST, None, None)
