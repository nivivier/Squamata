"""Construit la version web de Squama (Python dans le navigateur, grâce à Pyodide).

    .venv/bin/python outils/construire_web.py            construit dist/web/ et dist/Squama-web.zip
    .venv/bin/python outils/construire_web.py --servir   construit puis ouvre http://localhost:8766

Le résultat est un site statique : il suffit de copier le contenu de dist/web/
sur n'importe quel hébergement (mutualisé, GitHub Pages…), sans PHP ni base de données.

Ce qui est assemblé :
  - l'interface de l'application (squama/ui/), sans modification ;
  - web/api-web.js, qui remplace la partie Python de l'application ;
  - web/worker.js et web/execution_web.py, qui exécutent le programme de l'élève ;
  - squama/erreurs.py, les mêmes explications d'erreur que l'application
    (avec execution_web.py, dans python.json : les hébergeurs refusent souvent les .py) ;
  - Pyodide (Python compilé pour le navigateur), téléchargé une seule fois puis gardé
    dans build/ : les empreintes SHA-256 ci-dessous garantissent qu'il n'a pas été modifié.
"""

import builtins
import hashlib
import http.server
import json
import keyword
import os
import shutil
import sys
import urllib.request
import zipfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
from squama import VERSION, mises_a_jour, parametres  # noqa: E402

SOURCE_WEB = os.path.join(RACINE, "web")
SOURCE_UI = os.path.join(RACINE, "squama", "ui")
SORTIE = os.path.join(RACINE, "dist", "web")
ARCHIVE = os.path.join(RACINE, "dist", "Squama-web.zip")

# Pour changer de version de Pyodide : modifier PYODIDE_VERSION, supprimer les
# empreintes, lancer le script (il affiche les nouvelles), puis les recopier ici.
PYODIDE_VERSION = "314.0.8"
PYODIDE_URL = "https://cdn.jsdelivr.net/npm/pyodide@%s/" % PYODIDE_VERSION
PYODIDE_FICHIERS = {
    "pyodide.mjs": "1bb8cc14f9405aaa7cd4e00c12edd0a8539de9cc026618d6ee5a9663f367dc70",
    "pyodide.asm.mjs": "22514b8be6980e28a02c8b1d6387ce8dfe666fc4edf8d547cff5dce29ff4d972",
    "pyodide.asm.wasm": "e14d49ceca9b4a0e274ea918f3a898de2d3880b6e5573a6cfe1a2267ecc70329",
    "python_stdlib.zip": "2bd3394a145bfbbe5bbc9d9d6ab9136abbb986c6fef6c142b3a2962227aa5c28",
    "pyodide-lock.json": "5dc2fc119108bc148c7457dc86e7675b5c87e1cafd420b9c34c1eaef7b36c010",
}
CACHE_PYODIDE = os.path.join(RACINE, "build", "pyodide-" + PYODIDE_VERSION)

# Modules absents du navigateur : pas proposés par l'auto-complétion.
ABSENTS_WEB = {"turtle", "tkinter", "turtledemo", "idlelib", "_tkinter", "curses", "readline",
               "multiprocessing", "subprocess", "venv", "ensurepip", "dbm", "sqlite3", "ssl"}

PORT = int(os.environ.get("PORT", "8766"))


def _empreinte(chemin):
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def preparer_pyodide():
    os.makedirs(CACHE_PYODIDE, exist_ok=True)
    for nom, attendu in PYODIDE_FICHIERS.items():
        chemin = os.path.join(CACHE_PYODIDE, nom)
        if not os.path.exists(chemin) or (attendu and _empreinte(chemin) != attendu):
            print("Téléchargement de Pyodide :", nom)
            urllib.request.urlretrieve(PYODIDE_URL + nom, chemin)
        obtenu = _empreinte(chemin)
        if attendu and obtenu != attendu:
            os.remove(chemin)
            sys.exit("Empreinte inattendue pour %s : fichier refusé." % nom)
        if not attendu:
            print('    "%s": "%s",' % (nom, obtenu))
    return CACHE_PYODIDE


def infos_python():
    """Ce que l'auto-complétion doit connaître (mots-clés, fonctions, modules)."""
    from squama.interface import _contenu_modules

    with open(os.path.join(CACHE_PYODIDE, "pyodide-lock.json"), encoding="utf-8") as f:
        version_python = json.load(f)["info"]["python"]
    modules = {n: m for n, m in _contenu_modules().items() if n not in ABSENTS_WEB}
    return {
        "version": VERSION,
        "web": True,
        "python": version_python,
        "motsCles": [k for k in keyword.kwlist if not k.startswith("_")],
        "fonctions": sorted(n for n in dir(builtins) if not n.startswith("_") and n not in keyword.kwlist),
        "modules": modules,
        "modulesStandards": sorted(n for n in sys.stdlib_module_names
                                   if not n.startswith("_") and n not in ABSENTS_WEB),
        "reglages": parametres.regles_interface(),  # défauts, choix et bornes (voir api-web.js)
        "limites": parametres.LIMITES,
        "tailleMaxFichier": parametres.TAILLE_MAX_FICHIER,
        "pageTelechargement": mises_a_jour.PAGE_TELECHARGEMENT,
        "pageProjet": mises_a_jour.PAGE_PROJET,
        "urlVersion": mises_a_jour.URL_VERSION,  # dernière version publiée (voir api-web.js)
    }


def versionner_fichiers(page_chemin):
    """Ajoute à chaque fichier de l'interface une empreinte de son contenu (app.js?v=…) : après
    une mise à jour, le navigateur charge les nouveaux fichiers au lieu de ceux qu'il a gardés
    en cache (sinon la page peut mélanger nouvel index.html et ancien app.js)."""
    # Le worker est chargé par api-web.js : son empreinte y est inscrite avant celle d'api-web.js.
    chemin_api = os.path.join(SORTIE, "api-web.js")
    with open(os.path.join(SORTIE, "worker.js"), "rb") as f:
        empreinte = hashlib.sha256(f.read()).hexdigest()[:10]
    with open(chemin_api, encoding="utf-8") as f:
        api = f.read()
    if 'new Worker("worker.js"' not in api:
        sys.exit('api-web.js : new Worker("worker.js" introuvable.')
    with open(chemin_api, "w", encoding="utf-8") as f:
        f.write(api.replace('new Worker("worker.js"', 'new Worker("worker.js?v=%s"' % empreinte))
    with open(page_chemin, encoding="utf-8") as f:
        page = f.read()
    for attribut, nom in (("href", "style.css"), ("src", "vendor/codemirror.js"),
                          ("src", "api-web.js"), ("src", "app.js")):
        with open(os.path.join(SORTIE, nom), "rb") as f:
            empreinte = hashlib.sha256(f.read()).hexdigest()[:10]
        balise = '%s="%s"' % (attribut, nom)
        if balise not in page:
            sys.exit("index.html : %s introuvable." % balise)
        page = page.replace(balise, '%s="%s?v=%s"' % (attribut, nom, empreinte))
    with open(page_chemin, "w", encoding="utf-8") as f:
        f.write(page)


def construire():
    dossier_pyodide = preparer_pyodide()
    if os.path.exists(SORTIE):
        shutil.rmtree(SORTIE)
    shutil.copytree(SOURCE_UI, SORTIE)

    # La page de l'application, avec l'API web chargée avant l'interface.
    page_chemin = os.path.join(SORTIE, "index.html")
    with open(page_chemin, encoding="utf-8") as f:
        page = f.read()
    balise = '<script src="app.js"></script>'
    if balise not in page:
        sys.exit("index.html : balise %s introuvable." % balise)
    page = page.replace(balise, '<script src="api-web.js"></script>\n  ' + balise)
    # 'unsafe-eval' ne sert qu'au pont de pywebview (application) : la version web s'en passe.
    if "script-src 'self' 'unsafe-eval';" not in page:
        sys.exit("index.html : Content-Security-Policy introuvable ou modifiée.")
    page = page.replace("script-src 'self' 'unsafe-eval';", "script-src 'self';")
    # La page peut lire le numéro de la dernière version publiée, sur le site officiel.
    if "connect-src 'self';" not in page:
        sys.exit("index.html : connect-src introuvable dans la Content-Security-Policy.")
    origine = "/".join(mises_a_jour.URL_VERSION.split("/")[:3])
    page = page.replace("connect-src 'self';", "connect-src 'self' %s;" % origine)
    with open(page_chemin, "w", encoding="utf-8") as f:
        f.write(page)

    for nom in ("api-web.js", "worker.js", "sw.js", ".htaccess"):
        shutil.copy2(os.path.join(SOURCE_WEB, nom), SORTIE)
    versionner_fichiers(page_chemin)
    # Les fichiers Python voyagent dans un fichier JSON : beaucoup d'hébergeurs
    # refusent d'envoyer des fichiers .py (erreur 403) ou essaient de les exécuter.
    fichiers_python = {
        "execution_web.py": os.path.join(SOURCE_WEB, "execution_web.py"),
        "squama/__init__.py": os.path.join(RACINE, "squama", "__init__.py"),
        "squama/erreurs.py": os.path.join(RACINE, "squama", "erreurs.py"),
        "squama/execution_eleve.py": os.path.join(RACINE, "squama", "execution_eleve.py"),
    }
    paquet = {}
    for nom, chemin in fichiers_python.items():
        with open(chemin, encoding="utf-8") as f:
            paquet[nom] = f.read()
    with open(os.path.join(SORTIE, "python.json"), "w", encoding="utf-8") as f:
        json.dump(paquet, f, ensure_ascii=False)
    shutil.copytree(dossier_pyodide, os.path.join(SORTIE, "pyodide"))

    with open(os.path.join(SORTIE, "infos-python.json"), "w", encoding="utf-8") as f:
        json.dump(infos_python(), f, ensure_ascii=False)

    # Dernière version publiée, lue par la page de présentation, l'application et la version web
    # pour signaler une mise à jour (voir mises_a_jour.py) : un tout petit fichier, à la place de l'API GitHub.
    with open(os.path.join(SORTIE, "version.json"), "w", encoding="utf-8") as f:
        json.dump({"version": VERSION}, f)

    construire_site()
    construire_ancienne_adresse()

    with zipfile.ZipFile(ARCHIVE, "w", zipfile.ZIP_DEFLATED) as z:
        for dossier, _, fichiers in os.walk(SORTIE):
            for nom in fichiers:
                chemin = os.path.join(dossier, nom)
                z.write(chemin, os.path.relpath(chemin, SORTIE))
    taille = sum(os.path.getsize(os.path.join(d, n)) for d, _, fs in os.walk(SORTIE) for n in fs)
    print("Version web construite : %s (%.1f Mo), archive %s"
          % (os.path.relpath(SORTIE, RACINE), taille / 1e6, os.path.relpath(ARCHIVE, RACINE)))


def construire_site():
    """dist/site : la page de présentation (squama.app), avec version.json, lu par l'application
    et la version web. Le dossier site/ n'est pas dans le dépôt : rien à faire s'il manque."""
    source = os.path.join(RACINE, "site")
    if not os.path.isdir(source):
        return
    sortie = os.path.join(RACINE, "dist", "site")
    shutil.rmtree(sortie, ignore_errors=True)
    shutil.copytree(source, sortie, ignore=shutil.ignore_patterns(".DS_Store"))
    with open(os.path.join(sortie, "version.json"), "w", encoding="utf-8") as f:
        json.dump({"version": VERSION}, f)
    # Numéro de version écrit directement dans la page (affiché même si version.json ne se charge pas).
    page = os.path.join(sortie, "index.html")
    with open(page, encoding="utf-8") as f:
        texte = f.read()
    texte = texte.replace('<span id="version"></span>', '<span id="version"> · v%s</span>' % VERSION)
    with open(page, "w", encoding="utf-8") as f:
        f.write(texte)
    print("Site construit : dist/site (à envoyer sur squama.app)")


def construire_ancienne_adresse():
    """dist/ancienne-adresse : à mettre à la place de nvivier.com/squamata. Les applications
    jusqu'à la 0.4.0 y lisent encore version.json ; le reste mène à la nouvelle version web."""
    sortie = os.path.join(RACINE, "dist", "ancienne-adresse")
    shutil.rmtree(sortie, ignore_errors=True)
    os.makedirs(sortie)
    with open(os.path.join(sortie, "version.json"), "w", encoding="utf-8") as f:
        json.dump({"version": VERSION}, f)
    with open(os.path.join(sortie, ".htaccess"), "w", encoding="utf-8") as f:
        f.write("""# Ancienne adresse de Squama : tout mène à https://web.squama.app/, sauf version.json,
# que les applications jusqu'à la 0.4.0 lisent encore ici.
<IfModule mod_headers.c>
  <Files "version.json">
    Header always set Access-Control-Allow-Origin "*"
    Header always set Cache-Control "no-cache"
  </Files>
</IfModule>
RewriteEngine On
RewriteRule ^version\\.json$ - [L]
RewriteRule ^(.*)$ https://web.squama.app/$1 [L,R=301]
""")


class Serveur(http.server.SimpleHTTPRequestHandler):
    """Comme un hébergement Apache avec le .htaccess (SANS_ENTETES=1 pour tester sw.js)."""

    extensions_map = dict(http.server.SimpleHTTPRequestHandler.extensions_map,
                          **{".mjs": "text/javascript", ".wasm": "application/wasm", ".py": "text/plain"})

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=SORTIE, **kwargs)

    def end_headers(self):
        if not os.environ.get("SANS_ENTETES"):
            self.send_header("Cross-Origin-Opener-Policy", "same-origin")
            self.send_header("Cross-Origin-Embedder-Policy", "require-corp")
        if self.path.split("?")[0].endswith("/version.json"):
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Cross-Origin-Resource-Policy", "cross-origin")
        if "/pyodide/" not in self.path:
            self.send_header("Cache-Control", "no-store")
        super().end_headers()


if __name__ == "__main__":
    construire()
    if "--servir" in sys.argv:
        print("Version web : http://localhost:%d" % PORT)
        http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Serveur).serve_forever()
