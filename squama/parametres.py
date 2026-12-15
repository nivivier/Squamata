"""Réglages de Squama, enregistrés dans un petit fichier JSON.

Emplacement :
  - Windows : %APPDATA%\\Squama\\parametres.json
  - macOS   : ~/Library/Application Support/Squama/parametres.json
  - Linux   : ~/.config/squama/parametres.json

L'application s'appelait Squamata : son ancien dossier est recopié au premier lancement.
"""

import json
import os
import shutil
import sys

from squama import fichiers

DEFAUTS = {
    "taille_police": 14,
    "position_console": "bas",  # "bas" ou "droite"
    "proportion_console": 0.35,  # part de la fenêtre occupée par la console
    "disposition_fichiers": "onglets",  # "onglets" (en haut de l'éditeur) ou "colonne" (à gauche)
    "largeur_fichiers": 170,  # largeur de la colonne des fichiers, en pixels
    "theme": "auto",  # "auto" (comme le système), "clair", "sombre", "fantaisie" ou "squama"
    "dernier_dossier": "",
    "verifier_mises_a_jour": True,  # une fois par jour, voir mises_a_jour.py
    "date_verification": "",  # jour de la dernière vérification réussie (AAAA-MM-JJ)
    "derniere_version": "",  # dernière version publiée, lue ce jour-là
}

# Seule source des valeurs permises : l'interface les reçoit au démarrage (Api.demarrer), et la
# version web aussi (infos-python.json, voir outils/construire_web.py).
CHOIX = {
    "position_console": ("bas", "droite"),
    "disposition_fichiers": ("onglets", "colonne"),
    "theme": ("auto", "clair", "sombre", "fantaisie", "squama"),
    "verifier_mises_a_jour": (True, False),
}
# Taille maximale d'un fichier ouvert (octets) : bien plus qu'un programme d'élève.
# Seule source : la version web la reçoit aussi (infos-python.json).
TAILLE_MAX_FICHIER = 2 * 1024 * 1024

LIMITES = {  # (minimum, maximum)
    "taille_police": (8, 40),
    "proportion_console": (0.15, 0.85),
    "largeur_fichiers": (110, 400),
}


def dossier_config(nom="Squama"):
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
        return os.path.join(base, nom)
    if sys.platform == "darwin":
        return os.path.expanduser("~/Library/Application Support/" + nom)
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(base, nom.lower())


def reprendre_ancien_dossier():
    """Recopie les réglages et les fichiers récents de Squamata (ancien nom), une seule fois.
    L'ancien dossier reste en place : une ancienne version installée peut encore s'en servir."""
    nouveau, ancien = dossier_config(), dossier_config("Squamata")
    if os.path.isdir(nouveau) or not os.path.isdir(ancien):
        return
    try:
        shutil.copytree(ancien, nouveau)
    except OSError:
        pass


def chemin_fichier():
    return os.path.join(dossier_config(), "parametres.json")


def charger():
    """Lit les réglages. Une valeur absente ou invalide reprend sa valeur par défaut."""
    reglages = dict(DEFAUTS)
    try:
        with open(chemin_fichier(), encoding="utf-8") as f:
            lus = json.load(f)
    except (OSError, ValueError):
        return reglages
    if isinstance(lus, dict):
        for cle, defaut in DEFAUTS.items():
            valeur = lus.get(cle)
            if isinstance(defaut, float) and isinstance(valeur, int) and not isinstance(valeur, bool):
                valeur = float(valeur)
            if isinstance(valeur, type(defaut)):
                reglages[cle] = valeur
    if reglages["theme"] == "squamata":  # thème renommé avec l'application
        reglages["theme"] = "squama"
    for cle, valeurs in CHOIX.items():
        if reglages[cle] not in valeurs:
            reglages[cle] = DEFAUTS[cle]
    for cle, (minimum, maximum) in LIMITES.items():
        reglages[cle] = max(minimum, min(maximum, reglages[cle]))
    return reglages


def regles_interface():
    """Valeurs par défaut, choix et bornes des réglages d'affichage, pour l'interface."""
    cles = set(CHOIX) | set(LIMITES)
    return {"defauts": {c: DEFAUTS[c] for c in cles}, "choix": CHOIX, "limites": LIMITES}


NB_RECENTS = 5


def chemin_recents():
    return os.path.join(dossier_config(), "recents.json")


def charger_recents():
    """Derniers fichiers ouverts ou enregistrés, du plus récent au plus ancien.

    Dans un fichier à part : l'interface peut changer les réglages (changer_reglages),
    mais pas cette liste, qui dit quels fichiers elle a le droit de rouvrir."""
    try:
        with open(chemin_recents(), encoding="utf-8") as f:
            lus = json.load(f)
    except (OSError, ValueError):
        return []
    if not isinstance(lus, list):
        return []
    return [c for c in lus if isinstance(c, str) and c][:NB_RECENTS]


def ajouter_recent(chemin):
    recents = [chemin] + [c for c in charger_recents() if c != chemin]
    _ecrire_json(chemin_recents(), recents[:NB_RECENTS])


def enregistrer(reglages):
    _ecrire_json(chemin_fichier(), reglages)


def _ecrire_json(chemin, donnees):
    try:
        os.makedirs(dossier_config(), exist_ok=True)
        # Écriture sûre (fichier provisoire au nom unique, puis remplacement).
        fichiers.ecrire(chemin, json.dumps(donnees, ensure_ascii=False, indent=2))
    except OSError:
        pass  # ne pas empêcher l'élève de travailler si le disque refuse
