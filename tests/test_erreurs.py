"""Tests des explications d'erreurs : python3 -m unittest discover tests"""

import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MARQUEUR = "\x1e"


def executer(code, entree="", nom="programme.py", autres=None):
    """Exécute du code élève comme le fait Squama. Renvoie (sortie, erreur ou None)."""
    with tempfile.TemporaryDirectory() as dossier:
        for n, c in (autres or {}).items():
            with open(os.path.join(dossier, n), "w", encoding="utf-8") as f:
                f.write(c)
        chemin = os.path.join(dossier, nom)
        with open(chemin, "w", encoding="utf-8") as f:
            f.write(textwrap.dedent(code))
        p = subprocess.run([sys.executable, os.path.join(RACINE, "main.py"), "--executer", chemin],
                           input=entree.encode(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           cwd=dossier, timeout=20)
    sortie = p.stdout.decode("utf-8")
    if MARQUEUR in sortie:
        avant, _, apres = sortie.partition(MARQUEUR)
        return avant, json.loads(apres.splitlines()[0])
    return sortie, None


class TestErreurs(unittest.TestCase):
    def verifier(self, code, ligne, *mots, **options):
        sortie, err = executer(code, **options)
        self.assertIsNotNone(err, "aucune erreur détectée. Sortie : %r" % sortie)
        texte = (err["explication"] or "") + " " + (err["conseil"] or "")
        for mot in mots:
            self.assertIn(mot, texte, err)
        self.assertEqual(err["ligne"], ligne, err)
        return err

    def test_else_avec_condition(self):
        # Pas « il manque les deux-points » : else ne prend pas de condition.
        for ligne in ("else x == 1:", "else x == 1"):
            err = self.verifier("x = 1\nif x == 2:\n    print(1)\n%s\n    print(2)\n" % ligne,
                                4, "else ne prend pas de condition", "elif")
            self.assertNotIn("deux-points « : » à la fin", err["explication"])

    def test_nom_python_de_l_erreur(self):
        err = self.verifier("print('Bonjour'\n", 1, "parenthèse")
        self.assertEqual(err["type"], "SyntaxError")
        _, err = executer("x = 1 / 0\n")
        self.assertEqual(err["type"], "ZeroDivisionError")

    def test_nombre_de_valeurs_pour_une_fonction_python(self):
        self.verifier("for i in range():\n    print(i)\n", 1, "« range » accepte au moins 1 valeur(s), mais en a reçu 0", "range(5)")
        self.verifier("x = input('a', 'b')\n", 1, "« input » accepte au plus 1 valeur(s), mais en a reçu 2")
        self.verifier("x = abs()\n", 1, "« abs » accepte 1 valeur(s), mais en a reçu 0")
        self.verifier("x = round()\n", 1, "Il manque une valeur pour appeler « round »")
        self.verifier("x = map(int)\n", 1, "« map » a besoin d'au moins 2 valeurs")

    def test_sortie_normale_et_input(self):
        sortie, err = executer("n = input('Nom ? ')\nprint('Bonjour', n, 'é')\n", entree="Léa\n")
        self.assertIsNone(err)
        self.assertEqual(sortie, "Nom ? Bonjour Léa é\n")

    # --- syntaxe ---
    def test_deux_points(self):
        self.verifier("x = 3\nif x > 2\n    print(x)\n", 2, "deux-points")

    def test_egal_comparaison(self):
        self.verifier("x = 3\nif x = 3:\n    print(x)\n", 2, "==")

    def test_parenthese_non_fermee(self):
        self.verifier("print('a'\nx = 3\n", 1, "jamais fermée")

    def test_guillemet(self):
        self.verifier("print('bonjour)\n", 1, "pas fermé")

    def test_indentation(self):
        self.verifier("for i in range(3):\nprint(i)\n", 2, "décalé")

    def test_indentation_en_trop(self):
        self.verifier("x = 1\n    y = 2\n", 2, "décalée")

    def test_apostrophe_typographique(self):
        self.verifier("print(’bonjour’)\n", 1, "apostrophe typographique")

    def test_espace_insecable(self):
        self.verifier("x =\u00a03\n", 1, "insécable")

    def test_print_sans_parentheses(self):
        self.verifier("print 'bonjour'\n", 1, "parenthèses")

    def test_else_if(self):
        self.verifier("x = 1\nif x:\n    pass\nelse if x:\n    pass\n", 4, "« else if » n'existe pas", "elif")

    # --- exécution ---
    def test_nom_inconnu_suggestion(self):
        self.verifier("compteur = 1\nprint(conteur)\n", 2, "compteur")

    def test_majuscule(self):
        self.verifier("Print('a')\n", 1, "« print »")

    def test_import_oublie(self):
        self.verifier("print(sqrt(4))\n", 1, "from math import sqrt")

    def test_concatenation(self):
        self.verifier("age = 15\nprint('Age : ' + age)\n", 2, "str(age)")

    def test_input_non_converti(self):
        err = self.verifier("n = input('n ? ')\nprint(n + 1)\n", 2, "ligne 1 : n = int(input('n ? '))", entree="3\n")
        self.assertNotIn("str(", err["conseil"])

    def test_calcul_dans_print(self):
        err = self.verifier('age = input("Âge ? ")\nprint("Dans 10 ans, tu auras", age + 10, "ans.")\n', 2,
                            "« age »", 'age = int(input("Âge ? "))', entree="16\n")
        self.assertNotIn("str(", err["conseil"])

    def test_texte_plus_nombre_pour_afficher(self):
        err = self.verifier("score = 12\nprint('Score : ' + score)\n", 2, "str(score)")
        self.assertNotIn("int(score", err["conseil"])

    def test_soustraction_texte(self):
        self.verifier("annee = input()\nprint(2026 - annee)\n", 2, "int(input())", entree="2009\n")

    def test_comparaison_texte_nombre(self):
        self.verifier("n = input()\nif n > 10:\n    pass\n", 2, "int(", entree="3\n")

    def test_int_virgule(self):
        self.verifier("x = int(input())\n", 1, "float()", entree="3,5\n")

    def test_int_vide(self):
        self.verifier("x = int(input())\n", 1, "sans rien écrire", entree="\n")

    def test_division_zero(self):
        self.verifier("a = 0\nprint(5 / a)\n", 2, "zéro")

    def test_indice(self):
        self.verifier("l = [1, 2, 3]\nprint(l[3])\n", 2, "commencent à 0")

    def test_dans_fonction(self):
        err = self.verifier("def f(l):\n    return l[10]\n\nf([1])\n", 2, "indice")
        self.assertEqual(err["fonction"], "f")

    def test_cle(self):
        self.verifier("d = {'a': 1}\nprint(d['b'])\n", 2, "'b'")

    def test_attribut_none(self):
        self.verifier("l = [1]\nl = l.append(2)\nl.append(3)\n", 3, "append")

    def test_methode_mal_ecrite(self):
        self.verifier("l = []\nl.apend(2)\n", 2, "append")

    def test_module_inconnu(self):
        self.verifier("import maths\n", 1, "math")

    def test_fichier_masque(self):
        self.verifier("import random\nprint(random.randint(1, 6))\n", 2, "Renomme",
                      autres={"random.py": "x = 1\n"})

    def test_appel_non_fonction(self):
        self.verifier("x = 2\nprint(2(x + 1))\n", 2, "*")

    def test_range_texte(self):
        self.verifier("n = input()\nfor i in range(n):\n    pass\n", 2, "int(", entree="3\n")

    def test_arguments(self):
        self.verifier("def f(a, b):\n    return a\nf(1)\n", 3, "manque")

    def test_recursion(self):
        self.verifier("def f(n):\n    return f(n)\nf(1)\n", 2, "infinie")

    def test_fichier_introuvable(self):
        self.verifier("open('absent.txt')\n", 1, "introuvable")

    def test_locale(self):
        self.verifier("total = 0\ndef f():\n    total = total + 1\nf()\n", 3, "global")

    def test_randint(self):
        self.verifier("import random\nrandom.randint(5, 1)\n", 2, "randint")


    def test_colonnes_de_l_erreur(self):
        # La partie exacte de la ligne qui a échoué, en caractères (même avec des accents avant).
        _, err = executer("def moyenne(notes):\n    return sum(notes) / len(notes)\n\nprint(moyenne([]))\n")
        debut, fin = err["colonnes"]
        self.assertEqual(err["code"][debut:fin], "sum(notes) / len(notes)")
        _, err = executer("é = [1, 2]\nprint('élève', é[5])\n")
        debut, fin = err["colonnes"]
        self.assertEqual(err["code"][debut:fin], "é[5]")


if __name__ == "__main__":
    unittest.main()
