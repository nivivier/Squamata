"""Exécution du programme de l'élève dans le navigateur (version web, avec Pyodide).

Équivalent de squamata/execution_eleve.py pour la version web : le programme
tourne dans un « worker » du navigateur (voir worker.js), qui fournit :
  - js_ecrire(texte)     : envoie du texte à la console ;
  - js_lire_ligne()      : attend la réponse de l'élève (None si on a cliqué sur Arrêter) ;
  - js_signaler(json)    : envoie une erreur expliquée en français.
Les explications viennent du même module que l'application : squamata/erreurs.py.
"""

import builtins
import json
import linecache
import os
import sys

# Modules de l'application qui n'existent pas dans le navigateur.
INDISPONIBLES = {
    "turtle": "dessiner avec turtle",
    "tkinter": "créer des fenêtres avec tkinter",
    "_tkinter": "créer des fenêtres avec tkinter",
}


# Python reste chargé d'une exécution à l'autre (le recharger prendrait plusieurs
# secondes). Pour que chaque exécution parte de zéro, comme dans l'application,
# on note l'état de départ et on le remet avant chaque programme (voir _remettre_a_neuf).
_DEPART = None
# Modules internes de Pyodide : à garder (les recharger casserait le lien avec le navigateur).
_INTERNES = ("pyodide", "_pyodide", "js", "pyodide_js", "micropip")


def _remettre_a_neuf():
    global _DEPART
    if _DEPART is None:
        contenus = {nom: dict(module.__dict__) for nom, module in sys.modules.items()
                    if module is not None and _a_remettre(nom)}
        _DEPART = (set(sys.modules), contenus, dict(builtins.__dict__), sys.getrecursionlimit())
        return
    modules, contenus, fonctions, limite = _DEPART
    # D'abord les fonctions de base (print, len…) : un programme a pu les remplacer,
    # et la suite de cette fonction s'en sert.
    builtins.__dict__.clear()
    builtins.__dict__.update(fonctions)
    # Modules importés par les programmes précédents : réimportés à neuf.
    for nom in list(sys.modules):
        if nom not in modules and nom.split(".")[0] not in _INTERNES:
            del sys.modules[nom]
    # Modules déjà chargés au départ (ex. math) : contenu d'origine
    # (« math.pi = 4 » ne doit pas durer jusqu'au programme suivant).
    for nom, contenu in contenus.items():
        module = sys.modules.get(nom)
        actuel = module.__dict__ if module is not None else None
        if actuel is not None and (len(actuel) != len(contenu)
                                   or any(contenu.get(k, _ABSENT) is not v for k, v in actuel.items())):
            module.__dict__.clear()
            module.__dict__.update(contenu)
    sys.setrecursionlimit(limite)


_ABSENT = object()


def _a_remettre(nom):
    """Modules dont le contenu est remis à neuf : pas Python lui-même (sys, builtins),
    ni Pyodide, ni Squamata (dont ce module, qui garde _DEPART)."""
    racine = nom.split(".")[0]
    return (racine not in _INTERNES and racine not in ("sys", "builtins", "__main__", "squamata")
            and nom != __name__)


class _Sortie:
    """Remplace sys.stdout / sys.stderr : le texte part directement vers la console."""

    encoding = "utf-8"
    errors = "replace"

    def __init__(self, ecrire):
        self._ecrire = ecrire

    def write(self, texte):
        if texte:
            self._ecrire(str(texte))
        return len(texte)

    def flush(self):
        pass

    def isatty(self):
        return False

    def writable(self):
        return True


class _Entree:
    """Remplace sys.stdin : sys.stdin.readline() attend la réponse de l'élève."""

    encoding = "utf-8"

    def __init__(self, lire):
        self._lire = lire

    def readline(self, *args):
        ligne = self._lire()
        if ligne is None:
            raise KeyboardInterrupt
        return ligne + "\n"

    def read(self, *args):
        return self.readline()

    def isatty(self):
        return False

    def readable(self):
        return True


def _explication(exc, chemin):
    try:
        from squamata.erreurs import expliquer

        info = expliquer(exc, chemin)
    except Exception as bug:  # ne jamais planter en expliquant une erreur
        info = {
            "categorie": "Erreur", "ligne": None, "fichier": chemin, "code": "", "fonction": None,
            "explication": str(exc), "conseil": None,
            "original": "%s: %s (explication indisponible : %s)" % (type(exc).__name__, exc, bug),
        }
    nom = getattr(exc, "name", None) or ""
    if isinstance(exc, ImportError) and nom.split(".")[0] in INDISPONIBLES:
        module = nom.split(".")[0]
        info["explication"] = ("Le module « %s » n'existe pas dans la version web de Squamata."
                               % module.lstrip("_"))
        info["conseil"] = ("Pour %s, utilise l'application Squamata installée sur l'ordinateur."
                           % INDISPONIBLES[module])
    return info


TAILLE_MAX_ONGLET = 1_000_000  # au-delà, un fichier créé par le programme n'est pas ouvert


def _fichiers_texte(dossier):
    """{nom: contenu} des fichiers texte du dossier (pas les sous-dossiers comme __pycache__)."""
    resultat = {}
    for nom in os.listdir(dossier):
        chemin = os.path.join(dossier, nom)
        if os.path.isfile(chemin) and os.path.getsize(chemin) <= TAILLE_MAX_ONGLET:
            contenu = _relire(chemin)
            if contenu is not None:
                resultat[nom] = contenu
    return resultat


def _relire(chemin):
    try:
        with open(chemin, encoding="utf-8") as f:
            return f.read()
    except (OSError, UnicodeDecodeError):  # fichier supprimé, ou devenu binaire
        return None


def executer(source, nom, autres, js_ecrire, js_lire_ligne, js_signaler, js_fichiers=None):
    """Exécute le programme de l'élève et renvoie le code de sortie (0 si tout va bien).

    autres : les autres onglets ouverts ({nom: contenu}, en JSON) ; ils sont écrits
    à côté du programme, qui peut donc les importer (import outils) ou les ouvrir
    (open("donnees.txt")).
    js_fichiers(json) : appelée à la fin avec les fichiers texte que le programme a
    modifiés ou créés ({nom: nouveau contenu}) : la page met leurs onglets à jour, ou
    ouvre un onglet pour un fichier qui n'en a pas.
    """
    _remettre_a_neuf()
    dossier = "/home/pyodide/eleve"
    os.makedirs(dossier, exist_ok=True)
    for ancien in os.listdir(dossier):  # fichiers d'onglets fermés depuis
        if ancien.endswith(".py"):
            os.remove(os.path.join(dossier, ancien))
    ecrits = {}
    for nom_autre, contenu in json.loads(autres).items():
        if os.path.basename(nom_autre) == nom_autre and nom_autre not in (".", ".."):
            with open(os.path.join(dossier, nom_autre), "w", encoding="utf-8") as f:
                f.write(contenu)
            ecrits[nom_autre] = contenu
    chemin = os.path.join(dossier, nom or "sans_titre.py")
    # Le fichier est écrit sur le disque virtuel : les explications d'erreur
    # y relisent les lignes de code (module linecache).
    with open(chemin, "w", encoding="utf-8") as f:
        f.write(source)
    # Python reste chargé entre deux exécutions : sans cela, les explications
    # liraient les lignes de la version précédente du programme.
    linecache.clearcache()
    avant = _fichiers_texte(dossier)  # dont ceux laissés par les programmes précédents

    sortie = _Sortie(js_ecrire)
    anciens = sys.stdout, sys.stderr, sys.stdin, builtins.input
    sys.stdout = sys.stderr = sortie
    sys.stdin = _Entree(js_lire_ligne)

    def entree(invite=""):
        if invite:
            sortie.write(str(invite))
        ligne = js_lire_ligne()
        if ligne is None:  # « Arrêter » pendant que le programme attendait une réponse
            raise KeyboardInterrupt
        return ligne

    builtins.input = entree
    sys.argv = [chemin]
    if dossier not in sys.path:
        sys.path.insert(0, dossier)
    os.chdir(dossier)

    globales = {"__name__": "__main__", "__file__": chemin, "__builtins__": builtins}
    try:
        exec(compile(source, chemin, "exec"), globales)
        return 0
    except SystemExit as exc:
        if exc.code is None or isinstance(exc.code, int):
            return exc.code or 0
        sortie.write(str(exc.code) + "\n")
        return 1
    except KeyboardInterrupt:
        return 1
    except BaseException as exc:
        js_signaler(json.dumps(_explication(exc, chemin)))
        return 1
    finally:
        sys.stdout, sys.stderr, sys.stdin, builtins.input = anciens
        if js_fichiers is not None:
            apres = _fichiers_texte(dossier)
            modifies = {n: c for n, c in apres.items()
                        if n != os.path.basename(chemin) and avant.get(n) != c}
            if modifies:
                js_fichiers(json.dumps(modifies))
