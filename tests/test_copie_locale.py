"""Tests de la copie locale (Windows, lecteur réseau), simulée avec des dossiers temporaires."""

import os
import tempfile
import time
import unittest

from squamata import copie_locale as cl


class TestCopieLocale(unittest.TestCase):
    def setUp(self):
        racine = tempfile.mkdtemp()
        self.reseau = os.path.join(racine, "G", "Squamata")
        self.base = os.path.join(racine, "LocalAppData", "Squamata", "app")
        os.makedirs(os.path.join(self.reseau, "_internal"))
        self.version_reseau("v1")

    def version_reseau(self, contenu):
        with open(os.path.join(self.reseau, "Squamata.exe"), "w") as f:
            f.write(contenu)
        with open(os.path.join(self.reseau, "_internal", "lib.dll"), "w") as f:
            f.write(contenu)

    def preparer(self, identifiant):
        return cl.preparer(self.reseau, self.base, identifiant, "Squamata.exe")

    def test_premiere_copie_puis_reutilisation(self):
        exe = self.preparer("0.2.7-aaa")
        self.assertEqual(exe, os.path.join(self.base, "0.2.7-aaa", "Squamata.exe"))
        self.assertTrue(os.path.isfile(os.path.join(self.base, "0.2.7-aaa", "_internal", "lib.dll")))
        self.assertTrue(os.path.isfile(os.path.join(self.base, "0.2.7-aaa", cl.MARQUEUR)))
        # Deuxième lancement : rien n'est recopié.
        avant = os.path.getmtime(exe)
        time.sleep(0.05)
        self.assertEqual(self.preparer("0.2.7-aaa"), exe)
        self.assertEqual(os.path.getmtime(exe), avant)

    def test_mise_a_jour_sur_le_reseau(self):
        self.preparer("0.2.7-aaa")
        self.version_reseau("v2")
        exe = self.preparer("0.2.7-bbb")  # même numéro de version, autre construction
        with open(exe) as f:
            self.assertEqual(f.read(), "v2")
        self.assertEqual(os.listdir(self.base), ["0.2.7-bbb"])  # l'ancienne copie est supprimée

    def test_copie_interrompue_ignoree_puis_nettoyee(self):
        reste = os.path.join(self.base, "0.2.7-aaa.copie-999")
        os.makedirs(reste)
        exe = self.preparer("0.2.7-aaa")
        self.assertTrue(os.path.isfile(exe))
        self.assertTrue(os.path.isdir(reste))  # récente : peut-être une copie en cours ailleurs
        vieux = time.time() - cl.DUREE_ABANDON - 60
        os.utime(reste, (vieux, vieux))
        self.preparer("0.2.7-aaa")
        self.assertFalse(os.path.exists(reste))

    def test_version_incomplete_refaite(self):
        cible = os.path.join(self.base, "0.2.7-aaa")
        os.makedirs(cible)
        with open(os.path.join(cible, "Squamata.exe"), "w") as f:
            f.write("morceau")  # pas de marqueur : copie ou suppression inachevée
        exe = self.preparer("0.2.7-aaa")
        with open(exe) as f:
            self.assertEqual(f.read(), "v1")

    def test_copie_impossible(self):
        os.makedirs(os.path.dirname(self.base))
        with open(self.base, "w") as f:  # un fichier à la place du dossier : copie impossible
            f.write("")
        with self.assertRaises(OSError):
            self.preparer("0.2.7-aaa")

    def test_identifiant_invalide(self):
        chemin = os.path.join(tempfile.mkdtemp(), "identifiant.txt")
        with open(chemin, "w") as f:
            f.write("..\\..\\Windows")
        with self.assertRaises(ValueError):
            cl._lire_identifiant(chemin)


if __name__ == "__main__":
    unittest.main()
