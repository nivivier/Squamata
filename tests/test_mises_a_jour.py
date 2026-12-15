"""Nouvelle version disponible : comparaison des numéros, une vérification par jour."""

import datetime
import tempfile
import unittest
from unittest import mock

from squamata import mises_a_jour, parametres


class TestNumeros(unittest.TestCase):
    def test_comparaison(self):
        self.assertTrue(mises_a_jour.plus_recente("0.3.13", "0.3.12"))
        self.assertTrue(mises_a_jour.plus_recente("0.10.0", "0.9.9"))  # pas un tri alphabétique
        self.assertTrue(mises_a_jour.plus_recente("1.0", "0.3.12"))
        self.assertFalse(mises_a_jour.plus_recente("0.3.12", "0.3.12"))
        self.assertFalse(mises_a_jour.plus_recente("0.3.11", "0.3.12"))

    def test_valeurs_invalides(self):
        for v in (None, "", "x", "1.2.beta", "<script>", 3):
            self.assertFalse(mises_a_jour.plus_recente(v, "0.3.12"))

    def test_lecture(self):
        with mock.patch.object(mises_a_jour, "_telecharger", return_value='{"version": "0.4.0"}'):
            self.assertEqual(mises_a_jour.lire_derniere_version(), "0.4.0")
        for texte in (None, "pas du json", '{"version": "abc"}', "[]"):
            with mock.patch.object(mises_a_jour, "_telecharger", return_value=texte):
                self.assertIsNone(mises_a_jour.lire_derniere_version())


class TestUneFoisParJour(unittest.TestCase):
    def setUp(self):
        self.dossier = tempfile.TemporaryDirectory()
        self.addCleanup(self.dossier.cleanup)
        patch = mock.patch.object(parametres, "dossier_config", return_value=self.dossier.name)
        patch.start()
        self.addCleanup(patch.stop)
        from squamata.interface import Api

        self.api = Api.__new__(Api)
        self.api._reglages = parametres.charger()

    def test_verifie_une_seule_fois_par_jour(self):
        with mock.patch.object(mises_a_jour, "lire_derniere_version", return_value="9.0.0") as lire:
            r = self.api.mise_a_jour()
            self.api.mise_a_jour()
        self.assertEqual(lire.call_count, 1)
        self.assertTrue(r["plusRecente"])
        self.assertEqual(r["derniere"], "9.0.0")
        self.assertEqual(parametres.charger()["date_verification"], datetime.date.today().isoformat())

    def test_desactivee(self):
        self.api._reglages["verifier_mises_a_jour"] = False
        with mock.patch.object(mises_a_jour, "lire_derniere_version") as lire:
            r = self.api.mise_a_jour()
        lire.assert_not_called()
        self.assertFalse(r["plusRecente"])

    def test_echec_reessaye_au_lancement_suivant(self):
        with mock.patch.object(mises_a_jour, "lire_derniere_version", return_value=None):
            r = self.api.mise_a_jour()
        self.assertIsNone(r["derniere"])
        self.assertEqual(parametres.charger()["date_verification"], "")


if __name__ == "__main__":
    unittest.main()
