"""Une version plus récente de Squama existe-t-elle ?

On lit un tout petit fichier, squama.app/version.json, calculé sur le serveur (version.php du
site) à partir des releases GitHub. Pas l'API GitHub directement : 60 demandes par heure et par
adresse, et toutes les machines d'un établissement sortent souvent par la même adresse.

Une seule vérification par jour (date gardée dans les réglages), en arrière-plan, délai court,
aucun identifiant envoyé. En cas d'échec (pas de réseau, proxy, pare-feu) : rien ne s'affiche.
"""

import json
import re
import ssl
import subprocess
import sys
import urllib.error
import urllib.request

URL_VERSION = "https://squama.app/version.json"  # calculé par version.php sur squama.app (dernière release GitHub)
PAGE_TELECHARGEMENT = "https://squama.app/#telechargements"  # le site propose le fichier du bon système
PAGE_PROJET = "https://squama.app/"  # lien de la fenêtre « À propos » (le site mène à GitHub)
DELAI = 5  # secondes


def numero(version):
    """« 0.3.12 » → (0, 3, 12) ; None si ce n'est pas un numéro de version."""
    if not isinstance(version, str) or not re.fullmatch(r"\d+(\.\d+){0,3}", version.strip()):
        return None
    return tuple(int(x) for x in version.strip().split("."))


def plus_recente(derniere, actuelle):
    a, b = numero(derniere), numero(actuelle)
    return a is not None and b is not None and a > b


def lire_derniere_version():
    """Numéro de la dernière version publiée, ou None si on n'a pas pu le lire."""
    texte = _telecharger()
    if texte is None:
        return None
    try:
        version = json.loads(texte).get("version")
    except (ValueError, AttributeError):
        return None
    return version if numero(version) else None


def _telecharger():
    requete = urllib.request.Request(URL_VERSION, headers={"User-Agent": "Squama", "Cache-Control": "no-cache"})
    try:
        with urllib.request.urlopen(requete, timeout=DELAI) as reponse:
            return reponse.read(10_000).decode("utf-8")
    except urllib.error.URLError as e:
        if not isinstance(e.reason, ssl.SSLError):
            return None
        # macOS, application autonome : Python ne trouve pas toujours les certificats.
    except Exception:
        return None
    if sys.platform == "darwin":  # curl est toujours là sur macOS, avec les certificats du système
        try:
            r = subprocess.run(["curl", "-sfL", "-m", str(DELAI), URL_VERSION],
                               capture_output=True, timeout=DELAI + 2)
            if r.returncode == 0:
                return r.stdout[:10_000].decode("utf-8")
        except Exception:
            pass
    return None
