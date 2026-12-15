"""Fichiers donnés par le système (Finder, fichier glissé sur la fenêtre)."""

import json
import os
import tempfile
import threading
import unittest
from unittest import mock

from squama import interface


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
        self.assertTrue(script.startswith("window.squama.ouvrirFichiers("))
        envoyes = json.loads(script[len("window.squama.ouvrirFichiers("):-1])
        self.assertEqual([(f["nom"], f["contenu"]) for f in envoyes], [("b.py", "x = 2\n")])

    def test_depot_sans_chemin_ignore(self):
        self.api.demarrer()
        self.api._fichiers_deposes({"dataTransfer": {"files": [{"name": "c.py"}]}})
        self.api._fichiers_deposes({})
        self.assertFalse(self.api._fenetre.recu.wait(0.3))




class TestLectureFichier(unittest.TestCase):
    def lire(self, nom, brut):
        with tempfile.TemporaryDirectory() as dossier:
            chemin = os.path.join(dossier, nom)
            with open(chemin, "wb") as f:
                f.write(brut)
            return interface._lire_fichier(chemin)

    def test_programme_tabulations_en_espaces(self):
        self.assertEqual(self.lire("prog.py", b"if x:\r\n\tprint(x)\r\n"), "if x:\n    print(x)\n")

    def test_donnees_gardent_leurs_tabulations(self):
        self.assertEqual(self.lire("notes.tsv", b"nom\tnote\r\nLea\t5\r\n"), "nom\tnote\nLea\t5\n")
        self.assertEqual(self.lire("notes.txt", b"a\tb"), "a\tb")


if __name__ == "__main__":
    unittest.main()
