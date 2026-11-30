"""Point d'entrée de Squamata.

Deux modes :
  - sans argument (ou avec un fichier .py) : ouvre l'éditeur ;
  - avec « --executer fichier.py » : exécute le programme de l'élève.
    Ce mode est utilisé en interne par l'éditeur, dans un processus séparé,
    pour que le programme de l'élève ne puisse pas bloquer l'éditeur.
"""

import sys


def main():
    if len(sys.argv) >= 3 and sys.argv[1] == "--executer":
        from squamata.execution_eleve import executer_fichier

        sys.exit(executer_fichier(sys.argv[2]))

    from squamata.interface import lancer

    fichier = sys.argv[1] if len(sys.argv) > 1 else None
    lancer(fichier)


if __name__ == "__main__":
    main()
