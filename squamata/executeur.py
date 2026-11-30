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


def commande_execution(chemin):
    """Commande qui relance Squamata en mode « exécution d'un fichier »."""
    if getattr(sys, "frozen", False):  # application compilée (PyInstaller)
        return [sys.executable, "--executer", chemin]
    racine = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return [sys.executable, os.path.join(racine, "main.py"), "--executer", chemin]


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

    def __init__(self):
        self.processus = None
        self.evenements = queue.Queue(TAILLE_FILE)
        self.arret_demande = False

    @property
    def en_cours(self):
        return self.processus is not None and self.processus.poll() is None

    def demarrer(self, chemin):
        self.arreter()
        self.evenements = queue.Queue(TAILLE_FILE)
        self.arret_demande = False
        env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1")
        options = {}
        if sys.platform == "win32":
            options["creationflags"] = subprocess.CREATE_NO_WINDOW
        else:
            # Groupe de processus à part : « Arrêter » arrête aussi les processus que le
            # programme a lui-même lancés (subprocess, multiprocessing…).
            options["start_new_session"] = True
        self.processus = subprocess.Popen(
            commande_execution(chemin),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            bufsize=0,
            cwd=os.path.dirname(os.path.abspath(chemin)),
            env=env,
            **options
        )
        fil = threading.Thread(target=self._lire, args=(self.processus, self.evenements), daemon=True)
        fil.start()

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
