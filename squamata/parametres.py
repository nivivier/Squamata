"""Réglages de Squamata, enregistrés dans un petit fichier JSON.

Emplacement :
  - Windows : %APPDATA%\\Squamata\\parametres.json
  - macOS   : ~/Library/Application Support/Squamata/parametres.json
  - Linux   : ~/.config/squamata/parametres.json
"""

import json
import os
import sys

from squamata import fichiers

TAILLE_MIN = 8
TAILLE_MAX = 40
LARGEUR_FICHIERS_MIN = 110
LARGEUR_FICHIERS_MAX = 400

DEFAUTS = {
    "taille_police": 14,
    "position_console": "bas",  # "bas" ou "droite"
    "proportion_console": 0.35,  # part de la fenêtre occupée par la console
    "disposition_fichiers": "onglets",  # "onglets" (en haut de l'éditeur) ou "colonne" (à gauche)
    "largeur_fichiers": 170,  # largeur de la colonne des fichiers, en pixels
    "theme": "auto",  # "auto" (comme le système), "clair", "sombre", "fantaisie" ou "squamata"
    "dernier_dossier": "",
    "verifier_mises_a_jour": True,  # une fois par jour, voir mises_a_jour.py
    "date_verification": "",  # jour de la dernière vérification réussie (AAAA-MM-JJ)
    "derniere_version": "",  # dernière version publiée, lue ce jour-là
}


def dossier_config():
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
        return os.path.join(base, "Squamata")
    if sys.platform == "darwin":
        return os.path.expanduser("~/Library/Application Support/Squamata")
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(base, "squamata")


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
    reglages["taille_police"] = max(TAILLE_MIN, min(TAILLE_MAX, reglages["taille_police"]))
    if reglages["position_console"] not in ("bas", "droite"):
        reglages["position_console"] = DEFAUTS["position_console"]
    if reglages["theme"] not in ("auto", "clair", "sombre", "fantaisie", "squamata"):
        reglages["theme"] = DEFAUTS["theme"]
    reglages["proportion_console"] = max(0.15, min(0.85, reglages["proportion_console"]))
    if reglages["disposition_fichiers"] not in ("onglets", "colonne"):
        reglages["disposition_fichiers"] = DEFAUTS["disposition_fichiers"]
    reglages["largeur_fichiers"] = max(LARGEUR_FICHIERS_MIN, min(LARGEUR_FICHIERS_MAX, reglages["largeur_fichiers"]))
    return reglages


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
    try:
        os.makedirs(dossier_config(), exist_ok=True)
        fichiers.ecrire(chemin_recents(), json.dumps(recents[:NB_RECENTS], ensure_ascii=False, indent=2))
    except OSError:
        pass


def enregistrer(reglages):
    try:
        os.makedirs(dossier_config(), exist_ok=True)
        # Écriture sûre (fichier provisoire au nom unique, puis remplacement).
        fichiers.ecrire(chemin_fichier(), json.dumps(reglages, ensure_ascii=False, indent=2))
    except OSError:
        pass  # ne pas empêcher l'élève de travailler si le disque refuse
