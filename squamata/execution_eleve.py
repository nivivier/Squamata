"""Exécution du programme de l'élève (côté processus séparé).

Ce module tourne dans un processus à part, lancé par executeur.py.
La sortie (print) part vers l'éditeur par un tuyau (pipe). En cas d'erreur,
on envoie une ligne spéciale : le caractère MARQUEUR suivi d'un JSON qui
décrit l'erreur en français. L'éditeur la reconnaît et l'affiche joliment.
"""

import builtins
import io
import json
import os
import sys

MARQUEUR = "\x1e"


def _preparer_flux():
    """Force l'UTF-8 et l'écriture immédiate (sans tampon) sur les tuyaux.

    Indispensable sous Windows et dans l'application compilée, où les flux
    standard peuvent être absents ou mal encodés.
    """
    for fd, nom, mode in ((0, "stdin", "rb"), (1, "stdout", "wb"), (2, "stderr", "wb")):
        try:
            brut = io.open(fd, mode, buffering=0, closefd=False)
        except OSError:
            continue
        if mode == "rb":
            flux = io.TextIOWrapper(io.BufferedReader(brut), encoding="utf-8", errors="replace")
        else:
            flux = io.TextIOWrapper(brut, encoding="utf-8", errors="replace",
                                    newline="\n", write_through=True)
        setattr(sys, nom, flux)
        setattr(sys, "__%s__" % nom, flux)


def expliquer_sans_echec(exc, chemin):
    """L'erreur expliquée en français (erreurs.expliquer), ou au moins son message brut :
    on ne doit jamais planter en expliquant une erreur. Sert aussi à la version web."""
    try:
        from squamata.erreurs import expliquer

        return expliquer(exc, chemin)
    except Exception as bug:
        return {
            "categorie": "Erreur", "ligne": None, "fichier": chemin, "code": "", "fonction": None,
            "explication": str(exc), "conseil": None,
            "original": "%s: %s (explication indisponible : %s)" % (type(exc).__name__, exc, bug),
        }


def _signaler_erreur(exc, chemin):
    info = expliquer_sans_echec(exc, chemin)
    try:
        sys.stdout.flush()
    except Exception:
        pass
    # stdout et stderr sont fusionnés côté éditeur : on écrit sur stdout
    # pour garder l'ordre exact avec les print() de l'élève.
    sys.stdout.write(MARQUEUR + json.dumps(info) + "\n")
    sys.stdout.flush()


def _fenetre_fermee(exc):
    """Vrai si l'erreur vient juste de la fermeture d'une fenêtre turtle/tkinter."""
    nom = type(exc).__name__
    if nom == "Terminator":
        return True
    if nom == "TclError" and "turtle" in sys.modules:
        return True
    return False


def _attendre_turtle():
    """Garde la fenêtre turtle ouverte à la fin du programme (comme turtle.done())."""
    turtle = sys.modules.get("turtle")
    if turtle is not None and getattr(turtle.Turtle, "_screen", None) is not None:
        try:
            turtle.mainloop()
        except Exception:
            pass


def attendre_puis_executer():
    """Mode « réserve » : le processus démarre à l'avance et attend le fichier à exécuter.

    Démarrer Python (surtout l'application compilée, et plus encore depuis un lecteur
    réseau surveillé par un antivirus) prend du temps : l'éditeur garde donc un processus
    prêt, qui reçoit sur sa première ligne d'entrée le chemin du programme (en JSON).
    """
    _preparer_flux()
    ligne = sys.stdin.readline()
    if not ligne:  # l'éditeur a été fermé sans utiliser cette réserve
        return 0
    return executer_fichier(json.loads(ligne), flux_prets=True)


def executer_fichier(chemin, flux_prets=False):
    """Exécute le fichier de l'élève et renvoie le code de sortie."""
    if not flux_prets:
        _preparer_flux()
    chemin = os.path.abspath(chemin)
    dossier = os.path.dirname(chemin)

    try:
        with open(chemin, encoding="utf-8") as f:
            source = f.read()
    except OSError as exc:
        _signaler_erreur(exc, chemin)
        return 1

    # Le programme de l'élève se comporte comme s'il était lancé seul :
    # il trouve ses propres modules et ses fichiers dans son dossier.
    sys.argv = [chemin]
    sys.path.insert(0, dossier)
    try:
        os.chdir(dossier)
    except OSError:
        pass
    if not hasattr(builtins, "exit"):
        builtins.exit = builtins.quit = sys.exit

    globales = {"__name__": "__main__", "__file__": chemin, "__builtins__": builtins}
    try:
        code = compile(source, chemin, "exec")
        exec(code, globales)
        _attendre_turtle()
    except SystemExit as exc:
        if exc.code is None or isinstance(exc.code, int):
            return exc.code or 0
        print(exc.code)
        return 1
    except KeyboardInterrupt:
        return 1
    except BaseException as exc:
        if _fenetre_fermee(exc):
            return 0
        _signaler_erreur(exc, chemin)
        return 1
    return 0
