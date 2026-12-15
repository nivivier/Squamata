"""Une seule fenêtre Squamata (Windows et Linux).

Sous Windows et Linux, un double-clic sur un fichier .py lance un nouveau Squamata avec le
fichier en argument. Si Squamata est déjà ouvert, ce nouveau lancement passe le fichier à
la fenêtre ouverte, qui l'ajoute dans un onglet, puis s'arrête sans ouvrir de fenêtre.
(macOS n'en a pas besoin : le Finder envoie le fichier à l'application déjà lancée.)

La fenêtre ouverte écoute sur un port local (127.0.0.1) ; le port et un jeton secret sont
dans un fichier du dossier de configuration de l'élève : un autre utilisateur de la même
machine ne peut pas s'y adresser. Si quoi que ce soit échoue, on ouvre une nouvelle fenêtre,
comme avant.
"""

import json
import os
import secrets
import socket
import threading

from . import parametres

DELAI = 3  # secondes d'attente au plus avant d'ouvrir une nouvelle fenêtre
TAILLE_MAX = 1_000_000


def chemin_fichier():
    return os.path.join(parametres.dossier_config(), "instance.json")


def transmettre(chemins):
    """Passe les fichiers à la fenêtre déjà ouverte. Vrai si elle les a reçus."""
    try:
        with open(chemin_fichier(), encoding="utf-8") as f:
            infos = json.load(f)
        port, jeton = int(infos["port"]), str(infos["jeton"])
        message = json.dumps({"jeton": jeton, "fichiers": [os.path.abspath(c) for c in chemins]})
        with socket.create_connection(("127.0.0.1", port), timeout=DELAI) as s:
            s.settimeout(DELAI)
            s.sendall(message.encode("utf-8") + b"\n")
            return _lire_ligne(s) == b"ok"
    except (OSError, ValueError, KeyError, TypeError):
        return False


def ecouter(recevoir):
    """Écoute les lancements suivants ; recevoir(chemins) est appelée dans un autre fil.
    Renvoie une fonction qui arrête d'écouter (et retire le fichier)."""
    jeton = secrets.token_hex(16)
    serveur = socket.socket()
    try:
        serveur.bind(("127.0.0.1", 0))
        serveur.listen(5)
        os.makedirs(parametres.dossier_config(), exist_ok=True)
        provisoire = chemin_fichier() + ".tmp"
        with open(provisoire, "w", encoding="utf-8") as f:
            json.dump({"port": serveur.getsockname()[1], "jeton": jeton, "pid": os.getpid()}, f)
        os.replace(provisoire, chemin_fichier())
    except OSError:
        serveur.close()
        return lambda: None

    def servir():
        while True:
            try:
                connexion, _ = serveur.accept()
            except OSError:  # serveur fermé
                return
            threading.Thread(target=repondre, args=(connexion,), daemon=True).start()

    def repondre(connexion):
        with connexion:
            try:
                connexion.settimeout(DELAI)
                message = json.loads(_lire_ligne(connexion).decode("utf-8"))
                if not secrets.compare_digest(str(message.get("jeton")), jeton):
                    return
                chemins = [c for c in message.get("fichiers") or [] if isinstance(c, str)]
                connexion.sendall(b"ok\n")
            except (OSError, ValueError, AttributeError):
                return
            recevoir(chemins)

    threading.Thread(target=servir, daemon=True).start()

    def arreter():
        serveur.close()
        try:  # seulement si c'est encore le nôtre (une autre fenêtre a pu le remplacer)
            with open(chemin_fichier(), encoding="utf-8") as f:
                le_notre = json.load(f).get("jeton") == jeton
            if le_notre:  # après la fermeture : Windows refuse de supprimer un fichier ouvert
                os.remove(chemin_fichier())
        except (OSError, ValueError, AttributeError):
            pass

    return arreter


def _lire_ligne(s):
    donnees = b""
    while not donnees.endswith(b"\n") and len(donnees) < TAILLE_MAX:
        morceau = s.recv(65536)
        if not morceau:
            break
        donnees += morceau
    return donnees.strip()
