"""Tests du lancement de programme (sans interface graphique)."""

import os
import queue
import tempfile
import time
import unittest

from squamata.executeur import Executeur


def evenements_jusqua_fin(ex, delai=15):
    fin, resultat = time.time() + delai, []
    while time.time() < fin:
        try:
            ev = ex.evenements.get(timeout=0.1)
        except queue.Empty:
            continue
        resultat.append(ev)
        if ev[0] == "fin":
            return resultat
    raise AssertionError("le programme ne s'est pas terminé : %r" % resultat)


class TestExecuteur(unittest.TestCase):
    def programme(self, code):
        dossier = tempfile.mkdtemp()
        chemin = os.path.join(dossier, "p.py")
        with open(chemin, "w", encoding="utf-8") as f:
            f.write(code)
        return chemin

    def executeur(self):
        ex = Executeur()
        self.addCleanup(ex.fermer)
        return ex

    def test_sortie_saisie_et_erreur(self):
        ex = self.executeur()
        ex.demarrer(self.programme("n = input('Nom ? ')\nprint('Salut', n)\nprint(1/0)\n"))
        time.sleep(0.5)
        ex.envoyer("Zoé")
        evs = evenements_jusqua_fin(ex)
        texte = "".join(v for g, v in evs if g == "texte")
        self.assertIn("Nom ? Salut Zoé", texte)
        erreurs = [v for g, v in evs if g == "erreur"]
        self.assertEqual(len(erreurs), 1)
        self.assertEqual(erreurs[0]["ligne"], 3)
        self.assertEqual(evs[-1], ("fin", 1))

    def test_arret_boucle_infinie(self):
        ex = self.executeur()
        ex.demarrer(self.programme("while True:\n    print('a')\n"))
        time.sleep(0.5)
        self.assertTrue(ex.en_cours)
        ex.arreter()
        evenements_jusqua_fin(ex)
        self.assertFalse(ex.en_cours)
        self.assertTrue(ex.arret_demande)

    def test_reserve(self):
        """Le processus préparé à l'avance exécute le programme comme un lancement direct."""
        ex = self.executeur()
        ex.preparer_reserve()
        time.sleep(1.5)  # la réserve a le temps de démarrer
        self.assertIsNotNone(ex._reserve)
        reserve = ex._reserve
        chemin = self.programme("import os, sys\nprint(os.path.samefile(os.getcwd(), os.path.dirname(sys.argv[0])))\n"
                                "print(input('? '))\n")
        ex.demarrer(chemin)
        self.assertIs(ex.processus, reserve)
        time.sleep(0.5)
        ex.envoyer("é ok")
        evs = evenements_jusqua_fin(ex)
        texte = "".join(v for g, v in evs if g == "texte")
        self.assertEqual(texte, "True\n? é ok\n")
        self.assertEqual(evs[-1], ("fin", 0))

    def test_reserve_differee_annulee_a_la_fermeture(self):
        """Fermé avant la fin du délai : aucune réserve n'est lancée."""
        ex = self.executeur()
        ex.preparer_reserve(delai=0.3)
        self.assertIsNone(ex._reserve)  # pas encore lancée
        ex.fermer()
        time.sleep(0.6)
        self.assertIsNone(ex._reserve)

    def test_marqueur_coupe_en_morceaux(self):
        q = queue.Queue()
        reste = Executeur._extraire('avant\x1e{"ligne": ', q)
        reste = Executeur._extraire(reste + '2}\napres', q)
        self.assertEqual(reste, "")
        self.assertEqual(list(q.queue), [("texte", "avant"), ("erreur", {"ligne": 2}), ("texte", "apres")])


if __name__ == "__main__":
    unittest.main()
