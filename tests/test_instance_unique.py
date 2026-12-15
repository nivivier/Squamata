"""Une seule fenêtre : un second lancement passe son fichier à la fenêtre ouverte."""

import os
import tempfile
import threading
import unittest
from unittest import mock

from squamata import instance_unique, parametres


class TestInstanceUnique(unittest.TestCase):
    def setUp(self):
        self.dossier = tempfile.TemporaryDirectory()
        patch = mock.patch.object(parametres, "dossier_config", return_value=self.dossier.name)
        patch.start()
        self.addCleanup(patch.stop)
        self.addCleanup(self.dossier.cleanup)

    def test_sans_fenetre_ouverte(self):
        self.assertFalse(instance_unique.transmettre(["a.py"]))

    def test_fichier_transmis(self):
        recus, fait = [], threading.Event()
        arreter = instance_unique.ecouter(lambda c: (recus.extend(c), fait.set()))
        try:
            self.assertTrue(instance_unique.transmettre(["exos/tortue.py"]))
            self.assertTrue(fait.wait(3))
            self.assertEqual(recus, [os.path.abspath("exos/tortue.py")])
        finally:
            arreter()
        self.assertFalse(os.path.exists(instance_unique.chemin_fichier()))
        self.assertFalse(instance_unique.transmettre(["a.py"]))  # fenêtre fermée : nouvelle fenêtre

    def test_mauvais_jeton_refuse(self):
        recus = []
        arreter = instance_unique.ecouter(recus.extend)
        try:
            import json

            with open(instance_unique.chemin_fichier(), encoding="utf-8") as f:
                infos = json.load(f)
            infos["jeton"] = "faux"
            with open(instance_unique.chemin_fichier(), "w", encoding="utf-8") as f:
                json.dump(infos, f)
            self.assertFalse(instance_unique.transmettre(["a.py"]))
            self.assertEqual(recus, [])
        finally:
            arreter()

    def test_fichier_perime(self):
        # Squamata s'est arrêté brutalement : le fichier reste, mais personne n'écoute.
        os.makedirs(parametres.dossier_config(), exist_ok=True)
        with open(instance_unique.chemin_fichier(), "w", encoding="utf-8") as f:
            f.write('{"port": 1, "jeton": "x"}')
        self.assertFalse(instance_unique.transmettre(["a.py"]))


if __name__ == "__main__":
    unittest.main()
