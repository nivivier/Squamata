"""Windows : lancer Squamata depuis une copie sur le disque du poste.

Dans les établissements, l'application est souvent posée sur un lecteur réseau
(ex. G:\\). Elle démarre alors lentement : chaque fichier (Python, .NET, WebView2…)
traverse le réseau et passe par l'antivirus. Quand Squamata est lancé depuis un
lecteur réseau, il se copie donc dans le dossier de l'élève sur le poste
(%LOCALAPPDATA%\\Squamata\\app\\<identifiant>) et se relance depuis cette copie.

- Le dossier du lecteur réseau reste la référence : chaque construction porte un
  identifiant unique (écrit par build.py). Si l'application change sur le réseau,
  la nouvelle version est copiée au lancement suivant, et l'ancienne copie supprimée.
- La copie se fait dans un dossier provisoire, renommé seulement une fois complète :
  une copie interrompue n'est jamais utilisée.
- En cas de problème (disque plein, droits…), Squamata démarre depuis le réseau,
  comme avant.

Variable d'environnement SQUAMATA_COPIE_LOCALE : « 0 » désactive la copie,
« 1 » la force (pour essayer depuis un disque local).

Ce module est importé avant tout le reste (voir main.py) : il doit rester léger.
"""

import os
import shutil
import subprocess
import sys
import time

FICHIER_IDENTIFIANT = os.path.join("squamata", "identifiant.txt")
VARIABLE_LANCEUR = "SQUAMATA_LANCEUR"   # chemin du Squamata.exe du réseau, transmis à la copie
DUREE_ABANDON = 15 * 60                 # s : un dossier provisoire plus vieux est un reste de copie interrompue
MARQUEUR = ".copie-complete"            # créé en dernier, supprimé en premier


def relancer_si_besoin():
    """Appelée au tout début de main.py. Ne revient pas si Squamata a été relancé localement."""
    if sys.platform != "win32" or not getattr(sys, "frozen", False):
        return
    if os.environ.get(VARIABLE_LANCEUR):  # on est déjà la copie locale
        return
    reglage = os.environ.get("SQUAMATA_COPIE_LOCALE", "")
    dossier_app = os.path.dirname(os.path.abspath(sys.executable))
    if reglage == "0" or (reglage != "1" and not _sur_le_reseau(dossier_app)):
        return
    try:
        identifiant = _lire_identifiant(os.path.join(sys._MEIPASS, FICHIER_IDENTIFIANT))
        base = os.path.join(os.environ["LOCALAPPDATA"], "Squamata", "app")
        exe = preparer(dossier_app, base, identifiant, os.path.basename(sys.executable))
    except (OSError, KeyError, AttributeError, ValueError):
        return  # pas de copie possible : on démarre depuis le réseau
    if exe is None:
        return
    env = dict(os.environ)
    env[VARIABLE_LANCEUR] = os.path.abspath(sys.executable)
    try:
        subprocess.Popen([exe] + sys.argv[1:], cwd=os.getcwd(), env=env, close_fds=True)
    except OSError:
        return
    os._exit(0)


def lanceur():
    """Chemin du Squamata.exe d'origine (sur le réseau) si l'on tourne depuis la copie locale."""
    return os.environ.get(VARIABLE_LANCEUR) or None


def _sur_le_reseau(dossier):
    if dossier.startswith("\\\\"):  # chemin réseau direct (\\serveur\partage)
        return True
    import ctypes

    DRIVE_REMOTE = 4
    racine = os.path.splitdrive(dossier)[0] + "\\"
    return ctypes.windll.kernel32.GetDriveTypeW(racine) == DRIVE_REMOTE


def _lire_identifiant(chemin):
    with open(chemin, encoding="utf-8") as f:
        identifiant = f.read().strip()
    # Sert de nom de dossier : seulement des caractères simples.
    if not identifiant or not all(c.isalnum() or c in ".-_" for c in identifiant):
        raise ValueError("identifiant de construction invalide")
    return identifiant


def preparer(dossier_app, base, identifiant, nom_exe):
    """Copie dossier_app dans base/identifiant si besoin. Renvoie le chemin de l'exe local (ou None)."""
    cible = os.path.join(base, identifiant)
    exe = os.path.join(cible, nom_exe)
    complete = os.path.join(cible, MARQUEUR)
    if not os.path.isfile(complete):
        os.makedirs(base, exist_ok=True)
        if os.path.isdir(cible):  # dossier incomplet (suppression interrompue…) : on le refait
            shutil.rmtree(cible, ignore_errors=True)
        provisoire = "%s.copie-%d" % (cible, os.getpid())
        try:
            shutil.copytree(dossier_app, provisoire)
            open(os.path.join(provisoire, MARQUEUR), "w").close()
            _renommer(provisoire, cible)  # la copie complète apparaît d'un coup
        except OSError:
            shutil.rmtree(provisoire, ignore_errors=True)
            if not os.path.isfile(complete):  # un autre lancement a pu finir la copie avant nous
                return None
    _nettoyer(base, identifiant)
    return exe


def _renommer(source, cible, essais=15):
    """os.rename, en réessayant : juste après la copie, l'antivirus de Windows garde
    souvent les nouveaux fichiers ouverts quelques instants, ce qui bloque le renommage."""
    for essai in range(essais):
        try:
            os.rename(source, cible)
            return
        except FileExistsError:
            raise  # un autre lancement a fini sa copie avant nous
        except PermissionError:
            if essai == essais - 1:
                raise
            time.sleep(0.2)


def _nettoyer(base, garde):
    """Supprime les anciennes versions et les restes de copies interrompues."""
    maintenant = time.time()
    for nom in os.listdir(base):
        if nom == garde:
            continue
        chemin = os.path.join(base, nom)
        if ".copie-" in nom:
            try:
                if maintenant - os.path.getmtime(chemin) < DUREE_ABANDON:
                    continue  # peut-être une copie en cours (autre lancement)
            except OSError:
                continue
        # Marqueur d'abord : une version à moitié supprimée n'est plus jamais utilisée.
        # Une ancienne version encore ouverte ne peut pas être supprimée en entier :
        # le reste le sera à un prochain lancement.
        try:
            os.remove(os.path.join(chemin, MARQUEUR))
        except OSError:
            pass
        shutil.rmtree(chemin, ignore_errors=True)
