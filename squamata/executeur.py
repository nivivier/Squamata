"""Lancement et arrêt du programme de l'élève (côté éditeur).

Le programme tourne dans un processus séparé : une boucle infinie ne bloque
donc jamais l'éditeur, et le bouton « Arrêter » peut toujours l'interrompre.
Un fil (thread) lit la sortie du processus et la dépose dans une file
d'attente que l'interface vient vider régulièrement.
"""

import codecs
import json
import os
import queue
import signal
import subprocess
import sys
import threading

from squamata.execution_eleve import MARQUEUR

# Taille maximale de la file d'attente (en morceaux de 8 Ko). Quand elle est
# pleine, le programme de l'élève attend que la console ait tout affiché :
# un print() dans une boucle infinie ne peut donc pas saturer la mémoire.
TAILLE_FILE = 100


def _commande(*arguments):
    """Commande qui relance Squamata dans un mode d'exécution (voir main.py)."""
    if getattr(sys, "frozen", False):  # application compilée (PyInstaller)
        return [sys.executable, *arguments]
    racine = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return [sys.executable, os.path.join(racine, "main.py"), *arguments]


def commande_execution(chemin):
    """Commande qui exécute directement un fichier (sans passer par la réserve)."""
    return _commande("--executer", chemin)


def _lancer_processus(commande, dossier):
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1")
    options = {}
    if sys.platform == "win32":
        options["creationflags"] = subprocess.CREATE_NO_WINDOW
    else:
        # Groupe de processus à part : « Arrêter » arrête aussi les processus que le
        # programme a lui-même lancés (subprocess, multiprocessing…).
        options["start_new_session"] = True
    return subprocess.Popen(
        commande,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        bufsize=0,
        cwd=dossier,
        env=env,
        **options
    )


def _tuer_avec_descendants(processus):
    """Arrête le programme de l'élève et les processus qu'il a lancés."""
    try:
        if sys.platform == "win32":
            # /T : avec les processus enfants ; /F : sans attendre.
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(processus.pid)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           creationflags=subprocess.CREATE_NO_WINDOW, timeout=5)
        else:
            os.killpg(processus.pid, signal.SIGKILL)
    except (OSError, subprocess.SubprocessError):
        pass
    try:
        processus.kill()  # au cas où (taskkill absent, groupe déjà vide…)
    except OSError:
        pass


class Executeur:
    """Gère un programme en cours d'exécution.

    Événements déposés dans self.evenements :
      ("texte", str)      : texte affiché par le programme
      ("erreur", dict)    : erreur expliquée (voir erreurs.expliquer)
      ("fin", code)       : le programme est terminé
    """

    def __init__(self, reserve=True):
        self.processus = None
        self.evenements = queue.Queue(TAILLE_FILE)
        self.arret_demande = False
        # Processus démarré à l'avance, qui attend le prochain programme (voir
        # execution_eleve.attendre_puis_executer) : l'exécution démarre sans délai.
        self._utiliser_reserve = reserve
        self._ferme = False
        self._reserve = None
        self._verrou = threading.Lock()

    @property
    def en_cours(self):
        return self.processus is not None and self.processus.poll() is None

    def preparer_reserve(self, delai=0):
        """Démarre (en arrière-plan, après delai secondes) un processus prêt pour la prochaine exécution."""
        if self._utiliser_reserve:
            minuteur = threading.Timer(delai, self._remplir_reserve)
            minuteur.daemon = True
            minuteur.start()

    def _remplir_reserve(self):
        with self._verrou:
            if self._ferme:
                return
            if self._reserve is not None and self._reserve.poll() is None:
                return
            try:
                self._reserve = _lancer_processus(_commande("--reserve"), os.path.expanduser("~"))
            except OSError:
                self._reserve = None

    def _prendre_reserve(self, chemin):
        """Donne le programme à la réserve. Renvoie le processus, ou None (pas de réserve prête)."""
        with self._verrou:
            processus, self._reserve = self._reserve, None
        if processus is None or processus.poll() is not None:
            return None
        try:
            processus.stdin.write((json.dumps(chemin) + "\n").encode("utf-8"))
            processus.stdin.flush()
        except OSError:
            _tuer_avec_descendants(processus)
            return None
        return processus

    def fermer(self):
        """À la fermeture de l'éditeur : arrête le programme et la réserve."""
        self.arreter()
        with self._verrou:
            self._ferme = True  # un minuteur de preparer_reserve ne relancera plus rien
            processus, self._reserve = self._reserve, None
        if processus is not None:
            _tuer_avec_descendants(processus)
            try:
                processus.wait(timeout=2)
            except subprocess.TimeoutExpired:
                pass
            for flux in (processus.stdin, processus.stdout):
                try:
                    flux.close()
                except OSError:
                    pass

    def demarrer(self, chemin):
        self.arreter()
        self.evenements = queue.Queue(TAILLE_FILE)
        self.arret_demande = False
        chemin = os.path.abspath(chemin)
        self.processus = (self._prendre_reserve(chemin)
                          or _lancer_processus(commande_execution(chemin), os.path.dirname(chemin)))
        fil = threading.Thread(target=self._lire, args=(self.processus, self.evenements), daemon=True)
        fil.start()
        self.preparer_reserve()  # pour la prochaine fois

    def envoyer(self, ligne):
        """Envoie une ligne tapée par l'élève (réponse à input())."""
        if not self.en_cours:
            return
        try:
            self.processus.stdin.write((ligne + "\n").encode("utf-8"))
            self.processus.stdin.flush()
        except OSError:
            pass

    def arreter(self):
        if self.en_cours:
            self.arret_demande = True
            _tuer_avec_descendants(self.processus)

    def _lire(self, processus, evenements):
        decodeur = codecs.getincrementaldecoder("utf-8")("replace")
        tampon = ""
        while True:
            try:
                donnees = processus.stdout.read(8192)
            except (OSError, ValueError):
                break
            if not donnees:
                break
            if self.arret_demande:
                continue  # on vide le tuyau sans afficher la suite
            tampon += decodeur.decode(donnees).replace("\r", "")
            tampon = Executeur._extraire(tampon, evenements)
        tampon += decodeur.decode(b"", final=True)
        if tampon and not self.arret_demande:
            evenements.put(("texte", tampon))
        evenements.put(("fin", processus.wait()))

    @staticmethod
    def _extraire(tampon, evenements):
        """Sépare le texte normal des messages d'erreur. Renvoie le reste incomplet."""
        while tampon:
            i = tampon.find(MARQUEUR)
            if i < 0:
                evenements.put(("texte", tampon))
                return ""
            if i > 0:
                evenements.put(("texte", tampon[:i]))
            j = tampon.find("\n", i)
            if j < 0:
                return tampon[i:]  # message d'erreur pas encore complet
            try:
                evenements.put(("erreur", json.loads(tampon[i + 1:j])))
            except ValueError:
                evenements.put(("texte", tampon[i + 1:j + 1]))
            tampon = tampon[j + 1:]
        return ""
