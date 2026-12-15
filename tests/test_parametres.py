"""Réglages : valeurs lues, valeurs invalides ramenées à une valeur permise."""

import json
import os
import tempfile
import unittest
from unittest import mock

from squama import parametres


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


class TestAncienNom(unittest.TestCase):
    """L'application s'appelait Squamata : ses réglages sont repris."""

    def test_theme_renomme(self):
        r = TestDispositionFichiers.charger_avec(self, {"theme": "squamata"})
        self.assertEqual(r["theme"], "squama")

    def test_dossier_recopie_une_fois(self):
        with tempfile.TemporaryDirectory() as racine:
            dossiers = {"Squama": os.path.join(racine, "nouveau"), "Squamata": os.path.join(racine, "ancien")}
            os.makedirs(dossiers["Squamata"])
            with open(os.path.join(dossiers["Squamata"], "parametres.json"), "w", encoding="utf-8") as f:
                f.write('{"theme": "sombre"}')
            with mock.patch.object(parametres, "dossier_config", side_effect=lambda nom="Squama": dossiers[nom]):
                parametres.reprendre_ancien_dossier()
                with open(os.path.join(dossiers["Squama"], "parametres.json"), encoding="utf-8") as f:
                    self.assertIn("sombre", f.read())
                # Une deuxième fois : le nouveau dossier existe, on n'y touche plus.
                with open(os.path.join(dossiers["Squama"], "parametres.json"), "w", encoding="utf-8") as f:
                    f.write('{"theme": "clair"}')
                parametres.reprendre_ancien_dossier()
                with open(os.path.join(dossiers["Squama"], "parametres.json"), encoding="utf-8") as f:
                    self.assertIn("clair", f.read())
            self.assertTrue(os.path.isdir(dossiers["Squamata"]))  # l'ancien reste en place

    def test_sans_ancien_dossier(self):
        with tempfile.TemporaryDirectory() as racine:
            nouveau = os.path.join(racine, "nouveau")
            with mock.patch.object(parametres, "dossier_config",
                                   side_effect=lambda nom="Squama": os.path.join(racine, nom)):
                parametres.reprendre_ancien_dossier()
            self.assertFalse(os.path.exists(nouveau))


if __name__ == "__main__":
    unittest.main()
