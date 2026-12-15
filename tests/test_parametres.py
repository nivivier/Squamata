"""Réglages : valeurs lues, valeurs invalides ramenées à une valeur permise."""

import json
import os
import tempfile
import unittest
from unittest import mock

from squamata import parametres


class TestDispositionFichiers(unittest.TestCase):
    def charger_avec(self, contenu):
        with tempfile.TemporaryDirectory() as dossier:
            chemin = os.path.join(dossier, "parametres.json")
            with open(chemin, "w", encoding="utf-8") as f:
                json.dump(contenu, f)
            with mock.patch.object(parametres, "chemin_fichier", return_value=chemin):
                return parametres.charger()

    def test_par_defaut_en_onglets(self):
        r = self.charger_avec({})
        self.assertEqual(r["disposition_fichiers"], "onglets")
        self.assertEqual(r["largeur_fichiers"], 170)

    def test_colonne_gardee(self):
        r = self.charger_avec({"disposition_fichiers": "colonne", "largeur_fichiers": 250})
        self.assertEqual(r["disposition_fichiers"], "colonne")
        self.assertEqual(r["largeur_fichiers"], 250)

    def test_valeurs_invalides(self):
        r = self.charger_avec({"disposition_fichiers": "arbre", "largeur_fichiers": 5000})
        self.assertEqual(r["disposition_fichiers"], "onglets")
        self.assertEqual(r["largeur_fichiers"], parametres.LIMITES["largeur_fichiers"][1])
        r = self.charger_avec({"largeur_fichiers": 10})
        self.assertEqual(r["largeur_fichiers"], parametres.LIMITES["largeur_fichiers"][0])


if __name__ == "__main__":
    unittest.main()
