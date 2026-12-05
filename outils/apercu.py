"""Aperçu de l'interface dans un navigateur, sans pywebview (pour la mise au point).

    python outils/apercu.py      puis ouvrir http://localhost:8765

Python est remplacé par une fausse API : l'exécution affiche une sortie et une
erreur d'exemple. Pratique pour retoucher le style (ui/style.css) ou le JS.
"""

import builtins
import http.server
import json
import keyword
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
from squamata.interface import DOSSIER_UI, _contenu_modules  # noqa: E402

PORT = int(os.environ.get("PORT", "8765"))

EXEMPLE = '''# Mon premier programme
import math

prenom = input("Comment t'appelles-tu ? ")
print("Bonjour", prenom, "!")

age = input("Quel âge as-tu ? ")
print("Dans 10 ans, tu auras", age + 10, "ans.")
'''

INFOS = {
    "reglages": {"taille_police": 14, "position_console": "bas", "proportion_console": 0.35,
                 "theme": os.environ.get("THEME", "auto"), "dernier_dossier": ""},
    "plateforme": os.environ.get("OS", {"win32": "windows", "darwin": "mac"}.get(sys.platform, "linux")),
    "version": "aperçu",
    "python": sys.version.split()[0],
    "motsCles": keyword.kwlist,
    "fonctions": sorted(n for n in dir(builtins) if not n.startswith("_") and n not in keyword.kwlist),
    "modules": _contenu_modules(),
    "modulesStandards": sorted(getattr(sys, "stdlib_module_names", ["math", "random"])),
    "fichier": {"nom": "premier_programme.py", "contenu": EXEMPLE, "ref": "/eleve/premier_programme.py"},
}

ERREUR = {
    "categorie": "Erreur de type", "ligne": 8, "fichierCourant": True, "fonction": None,
    "code": 'print("Dans 10 ans, tu auras", age + 10, "ans.")',
    "explication": "Tu essaies de coller avec + un texte et un nombre entier (int).",
    "conseil": "Pour calculer avec un texte venant de input(), transforme-le en nombre : n = int(input())",
    "original": 'TypeError: can only concatenate str (not "int") to str',
}

# Servie comme fichier (/fausse-api.js) : la page interdit les scripts écrits dans le HTML.
FAUSSE_API = """
const INFOS = %s, ERREUR = %s;
window.pywebview = { api: new Proxy({}, { get: (_, nom) => async (...args) => {
  console.log("api." + nom, args);
  if (nom === "demarrer") return INFOS;
  if (nom === "executer") {
    setTimeout(() => squamata.recevoir([["texte", "Comment t'appelles-tu ? "]]), 300);
    return { nom: "premier_programme.py", enregistre: true };
  }
  if (nom === "envoyer") {
    setTimeout(() => squamata.recevoir([["texte", "Bonjour " + args[0] + " !\\nQuel âge as-tu ? "]]), 150);
    if (window.__deuxieme) setTimeout(() => squamata.recevoir([["erreur", ERREUR], ["fin", {code: 1, arrete: false}]]), 300);
    window.__deuxieme = true;
    return null;
  }
  if (nom === "arreter") { setTimeout(() => squamata.recevoir([["fin", {code: -9, arrete: true}]]), 100); return null; }
  if (nom === "enregistrer" && args[0]) return { nom: args[0].split("/").pop(), ref: args[0] };
  if (nom === "enregistrer" || nom === "enregistrer_sous") {
    const n = "programme_" + (window.__n = (window.__n || 0) + 1) + ".py";
    return n ? { nom: n, ref: "/eleve/" + n } : null;
  }
  if (nom === "ouvrir") {
    const n = "outils.py";
    return n ? { nom: n, ref: "/eleve/" + n, contenu: "def double(x):\\n    return 2 * x\\n" } : null;
  }
  if (nom === "fichiers_recents") return [
    { ref: "/Users/eleve/Documents/NSI/TP3/exercice2.py", nom: "exercice2.py", dossier: "Documents / NSI / TP3" },
    { ref: "/Users/eleve/Documents/NSI/TP2/tortue_spirale.py", nom: "tortue_spirale.py", dossier: "Documents / NSI / TP2" },
  ];
  if (nom === "ouvrir_recent") return { nom: args[0].split("/").pop(), ref: args[0], contenu: "for i in range(3):\\n    if i:\\n        print(i)\\n" };
  if (nom === "montrer_dans_dossier") return true;
  if (nom === "changer_reglages") return INFOS.reglages;
  return null;
}})};
"""


class Gestionnaire(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=DOSSIER_UI, **kwargs)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            with open(os.path.join(DOSSIER_UI, "index.html"), encoding="utf-8") as f:
                page = f.read()
            page = page.replace('<script src="app.js"></script>',
                                '<script src="fausse-api.js"></script><script src="app.js"></script>')
            return self._envoyer(page, "text/html")
        if self.path == "/fausse-api.js":
            return self._envoyer(FAUSSE_API % (json.dumps(INFOS), json.dumps(ERREUR)), "text/javascript")
        super().do_GET()

    def _envoyer(self, texte, genre):
        donnees = texte.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", genre + "; charset=utf-8")
        self.end_headers()
        self.wfile.write(donnees)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


if __name__ == "__main__":
    print("Aperçu de l'interface : http://localhost:%d" % PORT)
    http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Gestionnaire).serve_forever()
