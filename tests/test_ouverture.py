"""Fichiers donnés par le système (Finder, fichier glissé sur la fenêtre)."""

import json
import os
import tempfile
import threading
import unittest
from unittest import mock

from squamata import interface


class FausseFenetre:
    def __init__(self):
        self.scripts = []
        self.recu = threading.Event()

    def evaluate_js(self, script):
        self.scripts.append(script)
        self.recu.set()


class TestOuvertureDepuisLeSysteme(unittest.TestCase):
    def setUp(self):
        self.dossier = tempfile.mkdtemp()
        reglages = mock.patch.object(interface.parametres, "charger", return_value={})
        reglages.start()
        self.addCleanup(reglages.stop)
        for nom in ("enregistrer", "ajouter_recent"):  # ne rien écrire dans les vrais réglages
            faux = mock.patch.object(interface.parametres, nom)
            faux.start()
            self.addCleanup(faux.stop)
        self.api = interface.Api()
        self.addCleanup(self.api._executeur.fermer)
        self.api._fenetre = FausseFenetre()

    def fichier(self, nom, contenu):
        chemin = os.path.join(self.dossier, nom)
        with open(chemin, "w", encoding="utf-8") as f:
            f.write(contenu)
        return chemin

    def test_avant_que_l_interface_soit_prete(self):
        a = self.fichier("a.py", "print(1)\n")
        self.api._ouvrir_depuis_le_systeme([a])
        self.assertEqual(self.api._fenetre.scripts, [])  # rien envoyé à une page pas encore prête
        fichiers = self.api.demarrer()["fichiers"]
        self.assertEqual([f["nom"] for f in fichiers], ["a.py"])
        self.assertEqual(fichiers[0]["contenu"], "print(1)\n")
        self.assertTrue(self.api._connu(a))  # l'élève pourra l'enregistrer

    def test_interface_deja_prete(self):
        self.api.demarrer()
        b = self.fichier("b.py", "x = 2\n")
        self.api._fichiers_deposes({"dataTransfer": {"files": [{"name": "b.py", "pywebviewFullPath": b}]}})
        self.assertTrue(self.api._fenetre.recu.wait(2))
        script = self.api._fenetre.scripts[0]
        self.assertTrue(script.startswith("window.squamata.ouvrirFichiers("))
        envoyes = json.loads(script[len("window.squamata.ouvrirFichiers("):-1])
        self.assertEqual([(f["nom"], f["contenu"]) for f in envoyes], [("b.py", "x = 2\n")])

    def test_depot_sans_chemin_ignore(self):
        self.api.demarrer()
        self.api._fichiers_deposes({"dataTransfer": {"files": [{"name": "c.py"}]}})
        self.api._fichiers_deposes({})
        self.assertFalse(self.api._fenetre.recu.wait(0.3))


if __name__ == "__main__":
    unittest.main()
