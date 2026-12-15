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
    if len(sys.argv) >= 3 and sys.argv[1] == "--executer":
        from squamata.execution_eleve import executer_fichier

        sys.exit(executer_fichier(sys.argv[2]))
    if len(sys.argv) >= 2 and sys.argv[1] == "--reserve":
        from squamata.execution_eleve import attendre_puis_executer

        sys.exit(attendre_puis_executer())

    fichier = sys.argv[1] if len(sys.argv) > 1 else None
    # Windows, Linux : double-clic sur un .py alors que Squamata est ouvert → le fichier
    # arrive dans un onglet de la fenêtre ouverte, au lieu d'ouvrir une deuxième fenêtre.
    if fichier and sys.platform != "darwin":
        from squamata import instance_unique

        if sys.platform == "win32":
            try:  # la fenêtre ouverte aura le droit de passer devant (c'est nous que l'élève a lancés)
                import ctypes

                ctypes.windll.user32.AllowSetForegroundWindow(-1)  # ASFW_ANY
            except Exception:
                pass
        if instance_unique.transmettre([fichier]):
            sys.exit(0)

    from squamata.interface import lancer

    lancer(fichier)


if __name__ == "__main__":
    main()
