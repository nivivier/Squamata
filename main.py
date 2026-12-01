"""Point d'entrée de Squamata.

Trois modes :
  - sans argument (ou avec un fichier .py) : ouvre l'éditeur ;
  - avec « --executer fichier.py » : exécute le programme de l'élève ;
  - avec « --reserve » : pareil, mais démarre à l'avance et attend le chemin
    du programme sur son entrée (voir executeur.py).
Les deux derniers modes sont utilisés en interne par l'éditeur, dans un processus
séparé, pour que le programme de l'élève ne puisse pas bloquer l'éditeur.
"""

import sys


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("--executer", "--reserve"):
        # Windows, depuis un lecteur réseau : relance depuis une copie sur le poste.
        from squamata.copie_locale import relancer_si_besoin

        relancer_si_besoin()
    if len(sys.argv) >= 3 and sys.argv[1] == "--executer":
        from squamata.execution_eleve import executer_fichier

        sys.exit(executer_fichier(sys.argv[2]))
    if len(sys.argv) >= 2 and sys.argv[1] == "--reserve":
        from squamata.execution_eleve import attendre_puis_executer

        sys.exit(attendre_puis_executer())

    from squamata.interface import lancer

    fichier = sys.argv[1] if len(sys.argv) > 1 else None
    lancer(fichier)


if __name__ == "__main__":
    main()
