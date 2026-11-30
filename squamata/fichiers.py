"""Écriture sûre des fichiers (programmes de l'élève, réglages).

On écrit d'abord un fichier provisoire à côté, puis on le met à la place de
l'ancien : une coupure de courant ou un plantage en pleine écriture laisse
l'ancien fichier intact au lieu d'un fichier vide ou à moitié écrit.
"""

import os
import tempfile


def ecrire(chemin, texte):
    """Écrit texte (UTF-8, fins de ligne « \\n ») dans chemin. Lève OSError en cas d'échec."""
    chemin = os.path.realpath(chemin)  # un lien symbolique reste un lien : on écrit dans sa cible
    dossier = os.path.dirname(chemin)
    try:
        descripteur, provisoire = tempfile.mkstemp(prefix=".squamata-", suffix=".tmp", dir=dossier)
    except OSError:
        # Dossier où l'on peut modifier le fichier mais pas en créer un autre : écriture directe.
        with open(chemin, "w", encoding="utf-8", newline="\n") as f:
            f.write(texte)
        return
    try:
        with os.fdopen(descripteur, "w", encoding="utf-8", newline="\n") as f:
            f.write(texte)
        try:
            os.chmod(provisoire, os.stat(chemin).st_mode & 0o7777)  # garde les droits de l'ancien fichier
        except OSError:
            os.chmod(provisoire, 0o666 & ~_MASQUE)  # nouveau fichier : droits habituels
        try:
            os.replace(provisoire, chemin)
        except PermissionError:
            # Windows : fichier ouvert par un autre programme qui interdit le remplacement.
            # On écrit alors directement dedans, comme avant.
            with open(chemin, "w", encoding="utf-8", newline="\n") as f:
                f.write(texte)
            os.remove(provisoire)
    except BaseException:
        if os.path.exists(provisoire):
            try:
                os.remove(provisoire)
            except OSError:
                pass
        raise


def _lire_masque():
    """Masque de droits du processus (umask). Lu une fois, au chargement du module :
    le changer (même un instant) pendant que d'autres fils écrivent serait risqué."""
    masque = os.umask(0o022)
    os.umask(masque)
    return masque


_MASQUE = _lire_masque()
