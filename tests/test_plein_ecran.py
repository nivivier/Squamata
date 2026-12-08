"""Console en plein écran : la fenêtre suit, sans quitter un plein écran choisi par l'élève."""

import unittest
from unittest import mock

from squamata import interface


class FausseFenetre:
    def __init__(self):
        self.bascules = 0

    def toggle_fullscreen(self):
        self.bascules += 1


class TestPleinEcran(unittest.TestCase):
    def setUp(self):
        reglages = mock.patch.object(interface.parametres, "charger", return_value={})
        reglages.start()
        self.addCleanup(reglages.stop)
        self.api = interface.Api()
        self.addCleanup(self.api._executeur.fermer)
        self.api._fenetre = FausseFenetre()

    def test_entree_puis_sortie(self):
        self.api.plein_ecran(True)
        self.assertEqual(self.api._fenetre.bascules, 1)
        self.api.plein_ecran(True)  # déjà en plein écran : rien
        self.assertEqual(self.api._fenetre.bascules, 1)
        self.api.plein_ecran(False)
        self.assertEqual(self.api._fenetre.bascules, 2)
        self.api.plein_ecran(False)
        self.assertEqual(self.api._fenetre.bascules, 2)

    def test_fenetre_deja_en_plein_ecran(self):
        with mock.patch.object(self.api, "_fenetre_en_plein_ecran", return_value=True):
            self.api.plein_ecran(True)
            self.api.plein_ecran(False)
        self.assertEqual(self.api._fenetre.bascules, 0)  # l'élève reste en plein écran


if __name__ == "__main__":
    unittest.main()
