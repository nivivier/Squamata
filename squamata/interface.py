"""Fenêtre de Squamata et pont entre l'interface (HTML/JS) et Python.

L'interface est une page web (dossier ui/) affichée par le moteur web du
système (WebView2 sous Windows, WebKit sous macOS et Linux) grâce à pywebview.
Le JavaScript appelle les méthodes publiques de la classe Api avec
`await pywebview.api.nom_methode(...)`. Dans l'autre sens, Python appelle
les fonctions de `window.squamata` (voir ui/app.js).

Les attributs qui commencent par « _ » ne sont pas visibles depuis le JavaScript.
"""

import builtins
import json
import keyword
import os
import queue
import sys
import tempfile
import threading

import webview

from squamata import NOM, VERSION, parametres
from squamata.executeur import Executeur

DOSSIER_UI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ui")
ICONE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ressources", "icone.png")
TYPES_FICHIERS = ("Programmes Python (*.py)", "Tous les fichiers (*.*)")
INTERVALLE_ENVOI = 0.03        # secondes entre deux envois de sortie à l'interface
MAX_CARACTERES_PAR_ENVOI = 50000

# Modules dont l'auto-complétion connaît le contenu (après « math. » par exemple).
MODULES_CONNUS = (
    "math", "random", "turtle", "time", "datetime", "string", "statistics", "os", "sys",
    "json", "csv", "itertools", "collections", "fractions", "decimal", "copy", "re",
    "calendar", "functools", "tkinter", "cmath",
)


def _contenu_modules():
    import importlib

    resultat = {}
    for nom in MODULES_CONNUS:
        try:
            module = importlib.import_module(nom)
        except Exception:
            continue
        resultat[nom] = sorted(n for n in dir(module) if not n.startswith("_"))
    return resultat


def _lire_fichier(chemin):
    with open(chemin, "rb") as f:
        brut = f.read()
    try:
        texte = brut.decode("utf-8-sig")
    except UnicodeDecodeError:
        texte = brut.decode("cp1252", errors="replace")  # vieux fichiers Windows
    return texte.replace("\r\n", "\n").replace("\r", "\n").replace("\t", "    ")


class Api:
    def __init__(self, fichier_initial=None):
        self._fenetre = None
        self._chemin = None
        self._modifie = False
        self._fermeture_autorisee = False
        self._executeur = Executeur()
        self._chemin_execute = None
        self._reglages = parametres.charger()
        self._fichier_initial = fichier_initial

    # ------------------------------------------------------------------
    # Démarrage
    # ------------------------------------------------------------------
    def demarrer(self):
        """Appelée par l'interface quand elle est prête."""
        fichier = None
        if self._fichier_initial:
            fichier = self._ouvrir_chemin(self._fichier_initial)
        self._maj_titre()
        return {
            "reglages": self._reglages,
            "plateforme": {"win32": "windows", "darwin": "mac"}.get(sys.platform, "linux"),
            "version": VERSION,
            "python": sys.version.split()[0],
            "motsCles": [k for k in keyword.kwlist if not k.startswith("_")],
            "fonctions": sorted(n for n in dir(builtins) if not n.startswith("_")
                                and n not in keyword.kwlist),
            "modules": _contenu_modules(),
            "modulesStandards": sorted(n for n in getattr(sys, "stdlib_module_names", MODULES_CONNUS)
                                       if not n.startswith("_")),
            "fichier": fichier,
        }

    # ------------------------------------------------------------------
    # Fichiers
    # ------------------------------------------------------------------
    def _nom(self):
        return os.path.basename(self._chemin) if self._chemin else "sans titre"

    def _maj_titre(self):
        if self._fenetre:
            marque = " (modifié)" if self._modifie else ""
            self._fenetre.set_title("%s%s — %s" % (self._nom(), marque, NOM))

    def signaler_modification(self, modifie):
        self._modifie = bool(modifie)
        self._maj_titre()

    def _dossier_initial(self):
        if self._chemin:
            return os.path.dirname(self._chemin)
        dossier = self._reglages.get("dernier_dossier")
        return dossier if dossier and os.path.isdir(dossier) else os.path.expanduser("~")

    def _memoriser_dossier(self):
        self._reglages["dernier_dossier"] = os.path.dirname(self._chemin)
        parametres.enregistrer(self._reglages)

    def nouveau(self):
        self._chemin = None
        self._modifie = False
        self._maj_titre()
        return {"nom": self._nom()}

    def ouvrir(self):
        choix = self._fenetre.create_file_dialog(
            webview.FileDialog.OPEN, directory=self._dossier_initial(), file_types=TYPES_FICHIERS)
        if not choix:
            return None
        return self._ouvrir_chemin(choix[0] if isinstance(choix, (list, tuple)) else choix)

    def _ouvrir_chemin(self, chemin):
        chemin = os.path.abspath(chemin)
        try:
            contenu = _lire_fichier(chemin)
        except OSError as exc:
            return {"erreur": "Impossible d'ouvrir « %s » : %s" % (os.path.basename(chemin), exc.strerror or exc)}
        self._chemin = chemin
        self._modifie = False
        self._memoriser_dossier()
        self._maj_titre()
        return {"nom": self._nom(), "contenu": contenu}

    def enregistrer(self, contenu):
        if self._chemin is None:
            return self.enregistrer_sous(contenu)
        return self._ecrire(self._chemin, contenu)

    def enregistrer_sous(self, contenu):
        choix = self._fenetre.create_file_dialog(
            webview.FileDialog.SAVE, directory=self._dossier_initial(),
            save_filename=self._nom() if self._chemin else "mon_programme.py",
            file_types=TYPES_FICHIERS)
        if not choix:
            return None
        chemin = choix[0] if isinstance(choix, (list, tuple)) else choix
        if not chemin.lower().endswith(".py"):
            chemin += ".py"
        resultat = self._ecrire(chemin, contenu)
        if "erreur" not in resultat:
            self._chemin = os.path.abspath(chemin)
            self._memoriser_dossier()
            self._maj_titre()
            resultat["nom"] = self._nom()
        return resultat

    def _ecrire(self, chemin, contenu):
        try:
            with open(chemin, "w", encoding="utf-8", newline="\n") as f:
                f.write(contenu)
        except OSError as exc:
            return {"erreur": "Impossible d'enregistrer « %s » : %s. Essaie un autre dossier."
                              % (os.path.basename(chemin), exc.strerror or exc)}
        self._modifie = False
        self._maj_titre()
        return {"nom": os.path.basename(chemin)}

    # ------------------------------------------------------------------
    # Exécution
    # ------------------------------------------------------------------
    def executer(self, contenu):
        if self._chemin:
            resultat = self._ecrire(self._chemin, contenu)
            if "erreur" in resultat:
                return resultat
            chemin = self._chemin
        else:
            # Programme pas encore enregistré : on l'exécute depuis un fichier temporaire.
            dossier = os.path.join(tempfile.gettempdir(), "squamata")
            os.makedirs(dossier, exist_ok=True)
            chemin = os.path.join(dossier, "sans_titre.py")
            with open(chemin, "w", encoding="utf-8", newline="\n") as f:
                f.write(contenu)
        self._chemin_execute = os.path.abspath(chemin)
        try:
            self._executeur.demarrer(chemin)
        except OSError as exc:
            return {"erreur": "Impossible de lancer le programme : %s" % exc}
        threading.Thread(target=self._transmettre_sortie, args=(self._executeur.evenements,),
                         daemon=True).start()
        return {"nom": self._nom(), "enregistre": self._chemin is not None}

    def envoyer(self, ligne):
        self._executeur.envoyer(ligne)

    def arreter(self):
        self._executeur.arreter()

    def _transmettre_sortie(self, evenements):
        """Envoie la sortie du programme à l'interface, par paquets."""
        termine = False
        while not termine:
            paquet, taille = [], 0
            try:
                paquet.append(evenements.get(timeout=0.5))
            except queue.Empty:
                continue
            fin_envoi = INTERVALLE_ENVOI
            while taille < MAX_CARACTERES_PAR_ENVOI:
                try:
                    paquet.append(evenements.get(timeout=fin_envoi))
                except queue.Empty:
                    break
                fin_envoi = 0.005
                if paquet[-1][0] == "fin":
                    break
            envoi = []
            for genre, valeur in paquet:
                if genre == "texte":
                    if self._executeur.arret_demande:
                        continue  # après « Arrêter », on jette le reste
                    taille += len(valeur)
                elif genre == "erreur":
                    fichier = valeur.get("fichier")
                    valeur["fichierCourant"] = bool(fichier) and os.path.abspath(fichier) == self._chemin_execute
                    if not valeur["fichierCourant"] and fichier:
                        valeur["nomFichier"] = os.path.basename(fichier)
                elif genre == "fin":
                    termine = True
                    valeur = {"code": valeur, "arrete": self._executeur.arret_demande}
                envoi.append([genre, valeur])
            if envoi and self._fenetre:
                # evaluate_js attend que l'interface ait tout affiché : le programme
                # ne peut pas produire du texte plus vite que l'écran ne l'affiche.
                self._fenetre.evaluate_js("window.squamata.recevoir(%s)" % json.dumps(envoi))

    # ------------------------------------------------------------------
    # Réglages et fermeture
    # ------------------------------------------------------------------
    def changer_reglages(self, nouveaux):
        for cle, valeur in (nouveaux or {}).items():
            if cle in parametres.DEFAUTS:
                self._reglages[cle] = valeur
        parametres.enregistrer(self._reglages)
        self._reglages = parametres.charger()
        return self._reglages


    def quitter(self):
        """Appelée par l'interface quand l'élève a confirmé la fermeture."""
        self._fermeture_autorisee = True
        self._executeur.arreter()
        threading.Thread(target=self._fenetre.destroy, daemon=True).start()

    def _avant_fermeture(self):
        if self._fermeture_autorisee or not self._modifie:
            self._executeur.arreter()
            return True
        # Modifications non enregistrées : l'interface pose la question.
        threading.Thread(target=lambda: self._fenetre.evaluate_js("window.squamata.demanderFermeture()"),
                         daemon=True).start()
        return False


def lancer(fichier=None):
    api = Api(fichier)
    reglages = api._reglages
    sombre = reglages.get("theme") == "sombre"
    fenetre = webview.create_window(
        NOM,
        url=os.path.join(DOSSIER_UI, "index.html"),
        js_api=api,
        width=1100,
        height=740,
        min_size=(640, 420),
        background_color="#1e1f22" if sombre else "#ffffff",
        text_select=True,
    )
    api._fenetre = fenetre
    fenetre.events.closing += api._avant_fermeture
    # Sous Linux, l'icône de la fenêtre doit être donnée ici. Surtout pas sous macOS :
    # pywebview remplacerait l'icône du Dock par ce PNG sans marge, plus grand que
    # les autres icônes (sous macOS et Windows, l'icône vient de l'application).
    icone = ICONE if sys.platform.startswith("linux") and os.path.exists(ICONE) else None
    webview.start(debug=bool(os.environ.get("SQUAMATA_DEBUG")), private_mode=True, icon=icone)
    # La fenêtre est fermée. Des fils de pywebview peuvent encore attendre une page qui
    # n'existe plus (ex. la réponse à api.quitter() après « Ne pas enregistrer ») : sans
    # cette sortie immédiate, Python les attendrait indéfiniment et l'application resterait
    # bloquée. Les réglages et fichiers sont déjà écrits à ce stade.
    api._executeur.arreter()
    if sys.stdout:  # absent dans l'application autonome sans terminal
        sys.stdout.flush()
    os._exit(0)
