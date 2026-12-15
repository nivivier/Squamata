"""Fenêtre de Squama et pont entre l'interface (HTML/JS) et Python.

L'interface est une page web (dossier ui/) affichée par le moteur web du
système (WebView2 sous Windows, WebKit sous macOS et Linux) grâce à pywebview.
Le JavaScript appelle les méthodes publiques de la classe Api avec
`await pywebview.api.nom_methode(...)`. Dans l'autre sens, Python appelle
les fonctions de `window.squama` (voir ui/app.js).

Les attributs qui commencent par « _ » ne sont pas visibles depuis le JavaScript.
"""

import builtins
import datetime
import json
import keyword
import os
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import webbrowser

import webview

from squama import (NOM, VERSION, associations, barre_titre_mac, barre_titre_windows, clic_droit,
                      fichiers, instance_unique, mises_a_jour, parametres)
from squama.executeur import Executeur

ICI = os.path.dirname(os.path.abspath(__file__))
DOSSIER_UI = os.path.join(ICI, "ui")
ICONE = os.path.join(ICI, "ressources", "icone.png")
TYPES_FICHIERS = ("Programmes Python (*.py)", "Tous les fichiers (*.*)")
INTERVALLE_ENVOI = 0.03        # secondes entre deux envois de sortie à l'interface
MAX_CARACTERES_PAR_ENVOI = 50000
DELAI_RESERVE = 3          # s : voir demarrer()

# Textes de pywebview (menus de macOS, quelques fenêtres) : en français.
FRANCAIS = {
    "global.quitConfirmation": "Veux-tu vraiment quitter ?",
    "global.ok": "OK",
    "global.quit": "Quitter",
    "global.cancel": "Annuler",
    "global.saveFile": "Enregistrer le fichier",
    "cocoa.menu.about": "À propos de",  # suivi du nom de l'application
    "cocoa.menu.services": "Services",
    "cocoa.menu.view": "Présentation",
    "cocoa.menu.edit": "Édition",
    "cocoa.menu.hide": "Masquer",
    "cocoa.menu.hideOthers": "Masquer les autres",
    "cocoa.menu.showAll": "Tout afficher",
    "cocoa.menu.quit": "Quitter",
    "cocoa.menu.fullscreen": "Passer en mode plein écran",
    "cocoa.menu.cut": "Couper",
    "cocoa.menu.copy": "Copier",
    "cocoa.menu.paste": "Coller",
    "cocoa.menu.selectAll": "Tout sélectionner",
    "windows.fileFilter.allFiles": "Tous les fichiers",
    "windows.fileFilter.otherFiles": "Autres types de fichiers",
    "linux.openFile": "Ouvrir un fichier",
    "linux.openFiles": "Ouvrir des fichiers",
    "linux.openFolder": "Ouvrir un dossier",
}

# Modules dont l'auto-complétion connaît le contenu (après « math. » par exemple).
MODULES_CONNUS = (
    "math", "random", "turtle", "time", "datetime", "string", "statistics", "os", "sys",
    "json", "csv", "itertools", "collections", "fractions", "decimal", "copy", "re",
    "calendar", "functools", "tkinter", "cmath",
)


# Contenu des modules, calculé à la construction de l'application (voir build.py) :
# au démarrage, on évite ainsi d'importer turtle, tkinter… (lent depuis un lecteur réseau).
FICHIER_MODULES = os.path.join(ICI, "modules.json")


def _contenu_modules():
    try:
        with open(FICHIER_MODULES, encoding="utf-8") as f:
            precalcule = json.load(f)
        if precalcule.get("python") == sys.version.split()[0]:
            return precalcule["modules"]
    except (OSError, ValueError, AttributeError, KeyError):
        pass  # lancé depuis le code source : on calcule
    return calculer_contenu_modules()


def calculer_contenu_modules():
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
    texte = texte.replace("\r\n", "\n").replace("\r", "\n")
    # Tabulations → 4 espaces dans un programme seulement (mélangées aux espaces, Python
    # refuse le code). Un fichier de données (.txt, .tsv…) garde les siennes.
    if chemin.lower().endswith(".py"):
        texte = texte.replace("\t", "    ")
    return texte


class Api:
    """Pont entre l'interface et Python.

    Plusieurs fichiers peuvent être ouverts (onglets) : c'est l'interface qui sait
    quel onglet correspond à quel fichier. Chaque onglet a une « référence » :
    le chemin complet de son fichier, ou None s'il n'a jamais été enregistré.
    """

    def __init__(self, fichier_initial=None):
        self._fenetre = None
        self._barre_titre_mac = False  # macOS : barre d'outils fusionnée avec la barre de titre
        self._barre_titre_windows = False  # Windows : onglets dans la barre de titre
        self._fenetre_agrandie = False
        self._titre = "sans titre"
        self._modifie = False          # au moins un onglet a des modifications non enregistrées
        self._fermeture_autorisee = False
        self._executeur = Executeur()
        self._chemin_execute = None
        self._dossier_temporaire = None   # créé au premier programme exécuté sans fichier
        self._fichiers = set()            # fichiers ouverts ou enregistrés (voir _connu)
        self._reglages = parametres.charger()
        self._fichier_initial = fichier_initial
        self._interface_prete = False     # voir ouvrir_depuis_le_systeme
        self._a_ouvrir = []
        self._verrou_ouverture = threading.Lock()
        self._plein_ecran = False
        self._sortir_du_plein_ecran = False  # la fenêtre n'était pas en plein écran avant la console
        self._modules = None              # voir _preparer_modules

    # ------------------------------------------------------------------
    # Démarrage
    # ------------------------------------------------------------------
    def _preparer_modules(self):
        """Liste le contenu des modules (auto-complétion) pendant que la fenêtre se charge."""
        resultat = {}
        fil = threading.Thread(target=lambda: resultat.update(_contenu_modules()), daemon=True)
        fil.start()
        self._modules = (fil, resultat)

    def _modules_connus(self):
        if self._modules is None:
            return _contenu_modules()
        fil, resultat = self._modules
        fil.join()
        return resultat

    def demarrer(self):
        """Appelée par l'interface quand elle est prête."""
        # On prépare la première exécution, un peu après : depuis un lecteur réseau, lancer un
        # second Squama tout de suite ralentirait la fin du démarrage de l'interface.
        self._executeur.preparer_reserve(delai=DELAI_RESERVE)
        with self._verrou_ouverture:
            self._interface_prete = True
            chemins = ([self._fichier_initial] if self._fichier_initial else []) + self._a_ouvrir
            self._a_ouvrir = []
        return {
            "reglages": self._reglages,
            "plateforme": {"win32": "windows", "darwin": "mac"}.get(sys.platform, "linux"),
            "version": VERSION,
            "python": sys.version.split()[0],
            "motsCles": [k for k in keyword.kwlist if not k.startswith("_")],
            "fonctions": sorted(n for n in dir(builtins) if not n.startswith("_")
                                and n not in keyword.kwlist),
            "modules": self._modules_connus(),
            "modulesStandards": sorted(n for n in getattr(sys, "stdlib_module_names", MODULES_CONNUS)
                                       if not n.startswith("_")),
            "fichiers": [self._ouvrir_chemin(c) for c in chemins],
            "barreTitreMac": self._barre_titre_mac,
            "barreTitreWindows": self._barre_titre_windows,
            "limites": parametres.LIMITES,
        }

    def commande_fenetre(self, action):
        """Windows : boutons Réduire, Agrandir / Restaurer et Fermer dessinés par la page."""
        if action == "reduire":
            self._fenetre.minimize()
        elif action == "agrandir":
            if self._fenetre_agrandie:
                self._fenetre.restore()
            else:
                self._fenetre.maximize()
        elif action == "fermer":
            self._fenetre.destroy()  # passe par _avant_fermeture (modifications non enregistrées)

    def zone_editeur(self, zone):
        """Clic droit : position de l'éditeur, pour n'y proposer Commenter / Décommenter."""
        clic_droit.definir_zone_editeur(zone)

    def clic_droit_sur_code(self, oui):
        clic_droit.definir_clic_sur_code(oui)

    def zones_barre(self, zones):
        """macOS : boutons de la barre d'outils (le reste de la barre déplace la fenêtre)."""
        barre_titre_mac.definir_zones(zones)

    # ------------------------------------------------------------------
    # Fichiers
    # ------------------------------------------------------------------
    @staticmethod
    def _nom(ref):
        return os.path.basename(ref) if ref else "sans titre"

    def signaler_modification(self, modifie, titre=None):
        """modifie : un onglet au moins n'est pas enregistré ; titre : celui de la fenêtre."""
        self._modifie = bool(modifie)
        if titre and self._fenetre:
            self._fenetre.set_title("%s — %s" % (titre, NOM))

    def _dossier_initial(self, ref=None):
        if ref and os.path.isdir(os.path.dirname(ref)):
            return os.path.dirname(ref)
        dossier = self._reglages.get("dernier_dossier")
        return dossier if dossier and os.path.isdir(dossier) else os.path.expanduser("~")

    def _memoriser_dossier(self, chemin):
        self._reglages["dernier_dossier"] = os.path.dirname(chemin)
        parametres.enregistrer(self._reglages)

    def ouvrir(self, ref=None):
        """ref : fichier de l'onglet affiché (la fenêtre s'ouvre dans son dossier)."""
        choix = self._fenetre.create_file_dialog(
            webview.FileDialog.OPEN, directory=self._dossier_initial(ref), file_types=TYPES_FICHIERS)
        if not choix:
            return None
        return self._ouvrir_chemin(_premier(choix))

    def _ouvrir_chemin(self, chemin):
        chemin = os.path.abspath(chemin)
        try:
            if os.path.getsize(chemin) > parametres.TAILLE_MAX_FICHIER:
                return {"erreur": "« %s » est trop gros pour être un programme Python (plus de %d Mo)."
                                  % (os.path.basename(chemin), parametres.TAILLE_MAX_FICHIER // 2**20)}
            contenu = _lire_fichier(chemin)
        except OSError as exc:
            return {"erreur": "Impossible d'ouvrir « %s » : %s" % (os.path.basename(chemin), exc.strerror or exc)}
        self._memoriser_dossier(chemin)
        self._fichiers.add(chemin)
        parametres.ajouter_recent(chemin)
        return {"nom": self._nom(chemin), "contenu": contenu, "ref": chemin}

    def fichiers_recents(self):
        """Pour le menu à côté d'Ouvrir : les derniers fichiers qui existent encore."""
        return [{"ref": c, "nom": os.path.basename(c), "dossier": _dossier_lisible(c)}
                for c in parametres.charger_recents() if os.path.isfile(c)]

    def ouvrir_recent(self, chemin):
        # Seulement un fichier de la liste : la page ne peut pas faire lire n'importe quel fichier.
        if chemin not in parametres.charger_recents():
            return {"erreur": "Ce fichier n'est plus dans la liste des fichiers récents."}
        return self._ouvrir_chemin(chemin)

    def montrer_dans_dossier(self, ref):
        """Ouvre le dossier du fichier dans le Finder, l'Explorateur… (clic sur le chemin)."""
        if not self._connu(ref) or not os.path.exists(ref):
            return False
        try:
            if sys.platform == "darwin":
                subprocess.Popen(["open", "-R", ref])
            elif sys.platform == "win32":
                subprocess.Popen(["explorer", "/select,", ref])
            else:
                subprocess.Popen(["xdg-open", os.path.dirname(ref)])
        except OSError:
            return False
        return True

    def plein_ecran(self, actif):
        """Console en plein écran : la fenêtre passe aussi en plein écran. En sortant, elle ne
        quitte le plein écran que si c'est la console qui l'y avait mise."""
        if not self._fenetre:
            return
        if actif:
            if not self._fenetre_en_plein_ecran():
                self._sortir_du_plein_ecran = True
                self._basculer_plein_ecran()
        elif self._sortir_du_plein_ecran:
            self._sortir_du_plein_ecran = False
            if self._fenetre_en_plein_ecran():
                self._basculer_plein_ecran()

    def _basculer_plein_ecran(self):
        self._plein_ecran = not self._plein_ecran
        self._fenetre.toggle_fullscreen()

    def _fenetre_en_plein_ecran(self):
        if sys.platform == "darwin":  # l'élève a pu y entrer ou en sortir avec le bouton vert
            try:
                from webview.platforms.cocoa import BrowserView
                vue = BrowserView.instances.get(self._fenetre.uid)
                if vue:
                    return bool(vue.window.styleMask() & (1 << 14))  # NSWindowStyleMaskFullScreen
            except Exception:
                pass
        return self._plein_ecran  # ailleurs, seule la console met la fenêtre en plein écran

    def _ouvrir_depuis_le_systeme(self, chemins):
        """Fichiers donnés par le système : glissés sur la fenêtre ou sur l'icône du Dock,
        double-clic dans le Finder… Avant que l'interface soit prête, ils attendent demarrer()."""
        with self._verrou_ouverture:
            if not self._interface_prete:
                self._a_ouvrir.extend(chemins)
                return
        resultats = [self._ouvrir_chemin(c) for c in chemins]
        # Dans un autre fil : on peut être appelé depuis le fil principal de l'interface,
        # qu'evaluate_js bloquerait en attendant la réponse de la page.
        threading.Thread(target=lambda: self._fenetre.evaluate_js(
            "window.squama.ouvrirFichiers(%s)" % json.dumps(resultats)), daemon=True).start()

    def _fichiers_deposes(self, evenement):
        """Fichiers glissés sur la fenêtre (pywebview donne leur chemin complet)."""
        fichiers = (evenement.get("dataTransfer") or {}).get("files") or []
        chemins = [f["pywebviewFullPath"] for f in fichiers if f.get("pywebviewFullPath")]
        if chemins:
            self._ouvrir_depuis_le_systeme(chemins)

    def _connu(self, ref):
        """Vrai si ref est un fichier que l'élève a ouvert ou enregistré dans Squama.

        L'interface ne peut écrire que dans ces fichiers : même si une page piégée
        arrivait à appeler l'API, elle ne pourrait pas écrire ailleurs sur le disque.
        """
        return bool(ref) and ref in self._fichiers

    def enregistrer(self, ref, contenu):
        if not self._connu(ref):
            return self.enregistrer_sous(ref, contenu)
        return self._ecrire(ref, contenu)

    def enregistrer_sous(self, ref, contenu):
        choix = self._fenetre.create_file_dialog(
            webview.FileDialog.SAVE, directory=self._dossier_initial(ref),
            save_filename=self._nom(ref) if ref else "mon_programme.py",
            file_types=TYPES_FICHIERS)
        if not choix:
            return None
        chemin = _premier(choix)
        if not chemin.lower().endswith(".py"):
            chemin += ".py"
        resultat = self._ecrire(os.path.abspath(chemin), contenu)
        if "erreur" not in resultat:
            self._memoriser_dossier(resultat["ref"])
            parametres.ajouter_recent(resultat["ref"])
        return resultat

    def _ecrire(self, chemin, contenu):
        try:
            fichiers.ecrire(chemin, contenu)
        except OSError as exc:
            return {"erreur": "Impossible d'enregistrer « %s » : %s. Essaie un autre dossier."
                              % (os.path.basename(chemin), exc.strerror or exc)}
        self._fichiers.add(chemin)
        return {"nom": self._nom(chemin), "ref": chemin}

    # ------------------------------------------------------------------
    # Exécution
    # ------------------------------------------------------------------
    def executer(self, ref, contenu, nom=None):
        """Exécute le programme de l'onglet affiché (enregistré d'abord s'il a un fichier).

        nom : nom de l'onglet (utile à la version web seulement)."""
        if ref and not self._connu(ref):
            return {"erreur": "Ce fichier n'a pas été ouvert dans Squama : enregistre-le d'abord."}
        if ref:
            resultat = self._ecrire(ref, contenu)
            if "erreur" in resultat:
                return resultat
            chemin = ref
        else:
            # Programme pas encore enregistré : on l'exécute depuis un fichier temporaire,
            # dans un dossier réservé à l'utilisateur (un dossier commun comme /tmp/squama
            # pourrait être préparé par un autre utilisateur de l'ordinateur).
            if not self._dossier_temporaire or not os.path.isdir(self._dossier_temporaire):
                self._dossier_temporaire = tempfile.mkdtemp(prefix="squama-")
            chemin = os.path.join(self._dossier_temporaire, "sans_titre.py")
            try:
                with open(chemin, "w", encoding="utf-8", newline="\n") as f:
                    f.write(contenu)
            except OSError as exc:
                return {"erreur": "Impossible de préparer le programme : %s" % (exc.strerror or exc)}
        self._chemin_execute = os.path.abspath(chemin)
        try:
            self._executeur.demarrer(chemin)
        except OSError as exc:
            return {"erreur": "Impossible de lancer le programme : %s" % exc}
        threading.Thread(target=self._transmettre_sortie, args=(self._executeur.evenements,),
                         daemon=True).start()
        return {"nom": self._nom(ref), "enregistre": bool(ref)}

    def envoyer(self, ligne):
        self._executeur.envoyer(ligne)

    def arreter(self):
        self._executeur.arreter()

    def _transmettre_sortie(self, evenements):
        """Envoie la sortie du programme à l'interface, par paquets.

        Un paquet part toutes les INTERVALLE_ENVOI secondes, ou dès qu'il atteint
        MAX_CARACTERES_PAR_ENVOI : un print() dans une boucle infinie s'affiche donc
        au fil de l'eau, et la file d'attente limitée (voir executeur.py) freine le
        programme au lieu de tout accumuler en mémoire.

        Si un autre programme a été lancé entre-temps, la fin de celui-ci est
        lue mais pas envoyée : elle arrêterait l'affichage du nouveau programme.
        """
        termine = False
        while not termine:
            try:
                paquet = [evenements.get(timeout=0.5)]
            except queue.Empty:
                continue
            taille = len(paquet[0][1]) if paquet[0][0] == "texte" else 0
            limite = time.monotonic() + INTERVALLE_ENVOI
            while paquet[-1][0] != "fin" and taille < MAX_CARACTERES_PAR_ENVOI:
                reste = limite - time.monotonic()
                if reste <= 0:
                    break
                try:
                    paquet.append(evenements.get(timeout=reste))
                except queue.Empty:
                    break
                if paquet[-1][0] == "texte":
                    taille += len(paquet[-1][1])
            actuel = evenements is self._executeur.evenements
            envoi = []
            for genre, valeur in paquet:
                if genre == "texte":
                    if self._executeur.arret_demande or not actuel:
                        continue  # après « Arrêter » (ou une relance), on jette le reste
                elif genre == "erreur":
                    if not actuel:
                        continue
                    fichier = valeur.get("fichier")
                    valeur["fichierCourant"] = bool(fichier) and os.path.abspath(fichier) == self._chemin_execute
                    if fichier and not valeur["fichierCourant"] and os.path.isfile(fichier):
                        valeur["refFichier"] = os.path.abspath(fichier)
                    if not valeur["fichierCourant"] and fichier:
                        valeur["nomFichier"] = os.path.basename(fichier)
                elif genre == "fin":
                    termine = True
                    if not actuel:
                        continue
                    valeur = {"code": valeur, "arrete": self._executeur.arret_demande}
                envoi.append([genre, valeur])
            if envoi and self._fenetre:
                # evaluate_js attend que l'interface ait tout affiché : le programme
                # ne peut pas produire du texte plus vite que l'écran ne l'affiche.
                self._fenetre.evaluate_js("window.squama.recevoir(%s)" % json.dumps(envoi))

    # ------------------------------------------------------------------
    # Réglages et fermeture
    # ------------------------------------------------------------------
    def mise_a_jour(self):
        """Dernière version publiée (vérifiée au plus une fois par jour) et si elle est plus récente."""
        r = self._reglages
        if r["verifier_mises_a_jour"]:
            aujourd_hui = datetime.date.today().isoformat()
            if r["date_verification"] != aujourd_hui:
                derniere = mises_a_jour.lire_derniere_version()
                if derniere:
                    self.changer_reglages({"date_verification": aujourd_hui, "derniere_version": derniere})
        derniere = self._reglages["derniere_version"] if self._reglages["verifier_mises_a_jour"] else ""
        return {
            "actuelle": VERSION,
            "derniere": derniere or None,
            "plusRecente": mises_a_jour.plus_recente(derniere, VERSION),
        }

    def ouvrir_page_telechargement(self):
        webbrowser.open(mises_a_jour.PAGE_TELECHARGEMENT)

    def ouvrir_page_projet(self):
        webbrowser.open(mises_a_jour.PAGE_PROJET)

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
        threading.Thread(target=lambda: self._fenetre.evaluate_js("window.squama.demanderFermeture()"),
                         daemon=True).start()
        return False


def _premier(choix):
    """Fenêtre Ouvrir / Enregistrer de pywebview : un chemin, ou une liste selon le système."""
    return choix[0] if isinstance(choix, (list, tuple)) else choix


def _dossier_lisible(chemin):
    """Dossier d'un fichier, sans le début commun à tous (dossier personnel) :
    « Documents / NSI / TP3 » plutôt que « /Users/lea/Documents/NSI/TP3 »."""
    dossier = os.path.dirname(chemin)
    maison = os.path.expanduser("~")
    try:
        if os.path.commonpath([dossier, maison]) == maison:
            dossier = os.path.relpath(dossier, maison)
            if dossier == ".":
                return "Dossier personnel"
    except ValueError:  # Windows : autre lecteur que le dossier personnel
        pass
    morceaux = [m for m in dossier.replace("\\", "/").split("/") if m]
    return " / ".join(morceaux) or dossier


def _cmd_w_pour_les_onglets():
    """macOS : pywebview ferme la fenêtre avec Cmd+W avant que la page ne voie la touche.

    Avec les onglets, Cmd+W doit fermer l'onglet (comme dans un navigateur) :
    on laisse donc passer cette touche jusqu'à la page.
    """
    try:
        import AppKit
        import objc
        from webview.platforms import cocoa
    except Exception:  # autre système ou pywebview modifié : on garde le comportement normal
        return
    hote = cocoa.BrowserView.WebKitHost
    ancien = hote.keyDown_

    def keyDown_(self, event):
        if (event.modifierFlags() & AppKit.NSCommandKeyMask
                and (event.charactersIgnoringModifiers() or "").lower() == "w"):
            objc.super(hote, self).keyDown_(event)
        else:
            ancien(self, event)

    hote.keyDown_ = objc.selector(keyDown_, selector=b"keyDown:", signature=b"v@:@")


def _ouvrir_les_documents_mac(api):
    """macOS : le Finder (double-clic sur un .py, fichier glissé sur l'icône du Dock) ne donne
    pas le fichier en argument, il l'envoie à l'application déjà lancée (événement Apple
    « ouvrir des documents »). pywebview ne le reçoit pas : on l'ajoute à son délégué."""
    try:
        import AppKit
        import objc
        from webview.platforms import cocoa
    except Exception:
        return

    def application_openFiles_(self, application, chemins):
        api._ouvrir_depuis_le_systeme([str(c) for c in chemins])
        application.replyToOpenOrPrint_(AppKit.NSApplicationDelegateReplySuccess)

    objc.classAddMethods(cocoa.BrowserView.AppDelegate, [
        objc.selector(application_openFiles_, selector=b"application:openFiles:", signature=b"v@:@@"),
    ])


def _a_propos_mac(api):
    """macOS : « À propos de Squama » (menu de l'application) ouvre la fenêtre « À propos »
    de la page au lieu du petit panneau standard de macOS.

    pywebview recrée ses menus quand une fenêtre passe au premier plan : on modifie donc
    la fonction qui crée le menu de l'application, pour que l'entrée soit toujours branchée."""
    try:
        import Foundation
        import objc
        from webview.platforms import cocoa
    except Exception:
        return

    class CibleAPropos(Foundation.NSObject):
        @objc.typedSelector(b"v@:@")
        def aPropos_(self, _expediteur):
            # Dans un autre fil : evaluate_js bloquerait le fil principal, qui affiche la page.
            if api._fenetre:
                threading.Thread(target=lambda: api._fenetre.evaluate_js("window.squama.aPropos()"),
                                 daemon=True).start()

    cible = CibleAPropos.alloc().init()
    _GARDER.append(cible)  # le menu ne retient pas sa cible : elle doit rester en vie
    ancien = cocoa.BrowserView._add_app_menu

    def _add_app_menu(self, menu_principal, *args, **kwargs):
        ancien(self, menu_principal, *args, **kwargs)
        try:
            entree = menu_principal.itemAtIndex_(0).submenu().itemAtIndex_(0)
            if entree.action() == "orderFrontStandardAboutPanel:":
                entree.setTarget_(cible)
                entree.setAction_("aPropos:")
        except Exception:
            pass  # pywebview a changé : on garde le panneau standard

    cocoa.BrowserView._add_app_menu = _add_app_menu


_GARDER = []


def _options_navigateur():
    """Windows : WebView2 garde son profil d'un lancement à l'autre, ce qui accélère
    nettement le démarrage (en mode privé, il recrée un profil vide à chaque fois).
    Le profil ne contient rien d'utile à l'élève : réglages et fichiers sont gérés par Python."""
    if sys.platform != "win32" or not os.environ.get("LOCALAPPDATA"):
        return {"private_mode": True}
    import socket

    # Hors mode privé, pywebview utilise un port fixe : deux Squama ouverts
    # (ou deux élèves sur la même machine) se gêneraient. On prend un port libre.
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    return {
        "private_mode": False,
        "storage_path": os.path.join(os.environ["LOCALAPPDATA"], "Squama", "WebView2"),
        "http_port": port,
    }


def _au_premier_plan(fenetre):
    """Ramène la fenêtre devant les autres (fichier envoyé par un autre lancement)."""
    try:
        fenetre.restore()  # si elle était réduite dans la barre des tâches
    except Exception:
        pass
    if sys.platform == "win32":
        try:
            from System import Action

            formulaire = fenetre.native
            formulaire.Invoke(Action(formulaire.Activate))
        except Exception:
            pass


def lancer(fichier=None):
    parametres.reprendre_ancien_dossier()  # avant de lire les réglages
    api = Api(fichier)
    api._preparer_modules()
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
    if sys.platform == "win32":
        api._barre_titre_windows = barre_titre_windows.activer(fenetre, api)
    if sys.platform == "darwin":
        _cmd_w_pour_les_onglets()
        _ouvrir_les_documents_mac(api)
        _a_propos_mac(api)
        api._barre_titre_mac = barre_titre_mac.activer(fenetre)

    def ecouter_les_depots():
        # Le chemin des fichiers glissés n'est donné qu'aux écouteurs posés par pywebview.
        from webview.dom import DOMEventHandler

        fenetre.dom.document.events.dragover += DOMEventHandler(lambda e: None, prevent_default=True)
        fenetre.dom.document.events.drop += DOMEventHandler(api._fichiers_deposes, prevent_default=True)

    fenetre.events.loaded += ecouter_les_depots
    arreter_ecoute = lambda: None
    if sys.platform != "darwin":  # macOS : voir _ouvrir_les_documents_mac
        def fichiers_recus(chemins):
            if chemins:
                api._ouvrir_depuis_le_systeme(chemins)
            _au_premier_plan(fenetre)

        arreter_ecoute = instance_unique.ecouter(fichiers_recus)
    clic_droit.activer(fenetre)
    threading.Thread(target=associations.enregistrer, daemon=True).start()  # Windows : icône des .py
    webview.start(debug=bool(os.environ.get("SQUAMA_DEBUG")), icon=icone, localization=FRANCAIS,
                  **_options_navigateur())
    # La fenêtre est fermée. Des fils de pywebview peuvent encore attendre une page qui
    # n'existe plus (ex. la réponse à api.quitter() après « Ne pas enregistrer ») : sans
    # cette sortie immédiate, Python les attendrait indéfiniment et l'application resterait
    # bloquée. Les réglages et fichiers sont déjà écrits à ce stade.
    arreter_ecoute()
    api._executeur.fermer()
    if api._dossier_temporaire:
        shutil.rmtree(api._dossier_temporaire, ignore_errors=True)
    if sys.stdout:  # absent dans l'application autonome sans terminal
        sys.stdout.flush()
    os._exit(0)
