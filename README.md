<h1><a href="https://squama.app/"><img src="docs/logo-squama.png" alt="Squama" width="300"></a></h1>

Un éditeur Python **simple**, **léger** et **en français**, pour apprendre à programmer dans l’enseignement secondaire.

- Plusieurs fichiers ouverts dans des onglets : Nouveau, Ouvrir, Enregistrer, Enregistrer sous
  (Ctrl/Cmd+W ferme l'onglet, Ctrl+Tab passe à l'onglet suivant)
- Exécuter (F5) et Arrêter, avec une console où `input()` fonctionne
- Messages d'erreur expliqués en français, avec la ligne surlignée et un conseil
- Auto-complétion basique (après 2 lettres, ou Ctrl+Espace)
- Coloration syntaxique, numéros de ligne, indentation automatique
- Taille du texte avec le curseur de zoom en bas à droite (aussi Ctrl/Cmd + et −, Ctrl/Cmd 0 pour revenir à 100 %)
- Console en bas ou à droite (bouton à côté de la corbeille)
- Apparence automatique, claire, sombre ou fantaisie (couleurs vives et fleurs) (boutons dans la barre d’état, à gauche du zoom)

L'interface est une page web (HTML/CSS/JS) affichée par le moteur web du système grâce à
[pywebview](https://pywebview.flowrl.com/) : WebView2 sous Windows, WebKit sous macOS et Linux.
L'éditeur de code est [CodeMirror 6](https://codemirror.net/). Elle s'adapte à chaque système
(police, couleur d'accent, arrondis) et suit le mode sombre du système.

## Utiliser Squama (élèves)

Sans rien installer : **[web.squama.app](https://web.squama.app/)**, dans le navigateur.
Présentation : [squama.app](https://squama.app/).

Télécharger la dernière version pour son système :

| Système | Téléchargement |
|---|---|
| Windows 10 / 11 | [Squama-windows-installation.exe](https://github.com/nivivier/squama/releases/latest/download/Squama-windows-installation.exe) (installateur) ou [Squama-windows.zip](https://github.com/nivivier/squama/releases/latest/download/Squama-windows.zip) (version portable) |
| macOS | [Squama-macos.zip](https://github.com/nivivier/squama/releases/latest/download/Squama-macos.zip) |
| Linux | [Squama-linux.tar.gz](https://github.com/nivivier/squama/releases/latest/download/Squama-linux.tar.gz) |
| Site web (à héberger) | [Squama-web.zip](https://github.com/nivivier/squama/releases/latest/download/Squama-web.zip) — voir « Version web » plus bas |

Les versions précédentes sont dans l'onglet [*Releases*](https://github.com/nivivier/squama/releases).

- **Windows, installateur** : lancer `Squama-windows-installation.exe`. Par défaut, Squama s'installe pour
  l'utilisateur seul, sans droits administrateur (menu Démarrer, désinstallation dans *Paramètres > Applications*,
  « Ouvrir avec » pour les fichiers `.py`). Une nouvelle version s'installe par-dessus l'ancienne.
  Déploiement par un service informatique, pour tous les utilisateurs :
  `Squama-windows-installation.exe /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /ALLUSERS`.
- **Windows, version portable** (10 ou 11, avec WebView2, déjà présent sur ces versions) : décompresser le zip, ouvrir le dossier `Squama` et lancer `Squama.exe`.
  Si Windows affiche « Windows a protégé votre ordinateur », cliquer sur *Informations complémentaires* puis *Exécuter quand même*.
  Sur un lecteur réseau, garder le fichier `Squama.exe.config` à côté de `Squama.exe` : sans lui,
  Windows refuse de charger une partie de l'application (« Failed to resolve Python.Runtime.Loader.Initialize »).
  Si l'erreur persiste, débloquer le zip avant de l'extraire (clic droit > *Propriétés* > *Débloquer*).
  Depuis un lecteur réseau, Squama s'ouvre plus lentement (chaque fichier passe par le réseau et
  l'antivirus) : quand c'est possible, copier le dossier sur le disque de l'ordinateur.
- **macOS** : glisser `Squama.app` dans Applications. Au premier lancement, faire *clic droit > Ouvrir*
  (ou *Réglages Système > Confidentialité et sécurité > Ouvrir quand même*).
- **Linux** : lancer `Squama/Squama`. Le paquet WebKitGTK doit être installé
  (`gir1.2-webkit2-4.1` sur Debian/Ubuntu ; il l'est déjà sur la plupart des bureaux GNOME).

Ces avertissements viennent de l'absence de signature numérique payante. Ils n'apparaissent qu'une fois.

## Version web

La même interface, dans le navigateur : Python tourne sur l'ordinateur de l'élève grâce à
[Pyodide](https://pyodide.org/) (Python compilé pour le web). Le serveur ne fait que livrer
des fichiers : un **hébergement mutualisé** suffit, sans PHP ni base de données.

**Installer sur un hébergement** : décompresser `Squama-web.zip` et envoyer tout son contenu
(y compris le fichier caché `.htaccess`) dans un dossier du site, par FTP par exemple.
L'adresse du dossier ouvre directement Squama.

- Le fichier `.htaccess` (serveurs Apache, le cas de la plupart des mutualisés) ajoute deux
  en-têtes indispensables à `input()` et au bouton Arrêter. Sur un autre serveur, il faut ajouter
  ces en-têtes à toutes les réponses :
  `Cross-Origin-Opener-Policy: same-origin` et `Cross-Origin-Embedder-Policy: require-corp`.
  Sans eux, `sw.js` essaie de les ajouter lui-même (site en HTTPS obligatoire).
- Le site doit être servi en **HTTPS** (ou `localhost`).
- Premier chargement : environ 14 Mo (Python), ensuite gardé en cache par le navigateur.

**Différences avec l'application** :

- pas de `turtle` ni de `tkinter` (un message l'explique à l'élève) ;
- Ouvrir / Enregistrer : vraies fenêtres de fichiers dans Chrome et Edge ; dans Firefox et Safari,
  Ouvrir importe un fichier et Enregistrer le télécharge ;
- les onglets ouverts sont gardés dans le navigateur : recharger la page ne les perd pas ;
- certains raccourcis du navigateur ne peuvent pas être remplacés (ex. Ctrl/Cmd+N ouvre une fenêtre,
  Ctrl/Cmd+W ferme la page : on ferme un onglet de fichier avec sa croix) ;
- un programme peut importer les autres fichiers ouverts dans des onglets (`import outils`).


Il faut Python 3.10 ou plus récent.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python main.py                    # lancer l'éditeur
.venv/bin/python -m unittest discover tests # lancer les tests
.venv/bin/python outils/apercu.py           # voir l'interface dans un navigateur (http://localhost:8765)
```

Version web : `.venv/bin/python outils/construire_web.py --servir` construit `dist/web/` et l'ouvre sur
http://localhost:8766 (sans `--servir`, produit seulement `dist/web/` et `dist/Squama-web.zip`).

`outils/apercu.py` remplace Python par une fausse API : pratique pour retoucher le style sans relancer l'application.
Avec `SQUAMA_DEBUG=1`, l'application ouvre les outils de développement du moteur web.

### Organisation du code

| Fichier | Rôle |
|---|---|
| `main.py` | Point d'entrée (éditeur, ou exécution d'un programme élève avec `--executer`) |
| `squama/interface.py` | Fenêtre pywebview et pont Python ↔ interface (fichiers, exécution, réglages) |
| `squama/ui/index.html` | Structure de l'interface |
| `squama/ui/style.css` | Apparence : couleurs des thèmes, adaptations Windows / macOS / Linux |
| `squama/ui/app.js` | Logique de l'interface : éditeur, console, complétion, raccourcis |
| `squama/ui/vendor/` | CodeMirror empaqueté et police JetBrains Mono (ne pas modifier à la main) |
| `squama/executeur.py` | Lance et arrête le programme élève dans un processus séparé |
| `squama/execution_eleve.py` | Code qui tourne dans ce processus séparé |
| `squama/erreurs.py` | **Traduction des erreurs en français** |
| `squama/parametres.py` | Lecture et écriture des réglages |
| `squama/ressources/` | Icônes de l'application (.icns, .ico, .png), générées par `outils/icones.py` |
| `web/` | Version web : `api-web.js` (remplace `interface.py`), `worker.js` et `execution_web.py` (exécution avec Pyodide), `sw.js`, `.htaccess` |
| `outils/construire_web.py` | Assemble la version web dans `dist/web/` (télécharge et vérifie Pyodide) |
| `outils/video_erreur.mjs` | Enregistre la vidéo de démonstration du site (Chrome, Node et ffmpeg) |
| `interface_src/` | Sert uniquement à mettre à jour CodeMirror (`npm install && npm run build`) |

### Améliorer un message d'erreur

Tout se trouve dans `squama/erreurs.py` :

- erreurs de syntaxe : fonction `_expliquer_syntaxe()` ;
- `TypeError` et `ValueError` : listes `REGLES_TYPE` et `REGLES_VALEUR` (une expression régulière sur le message anglais de Python donne une explication et un conseil) ;
- autres erreurs : une fonction par type, déclarée dans `EXPLICATIONS`.

Ajouter un test dans `tests/test_erreurs.py` pour chaque nouveau cas.

### Construire l'application autonome

```bash
.venv/bin/pip install pyinstaller==6.22.3
.venv/bin/python build.py
```

Taille obtenue sous macOS : environ 40 Mo (17 Mo zippé).

Le résultat se trouve dans `dist/`. PyInstaller construit uniquement pour le système sur lequel il tourne. Pour obtenir les trois versions, on utilise GitHub Actions (`.github/workflows/build.yml`) : lancement manuel depuis l'onglet *Actions*, ou automatique en poussant une étiquette `v0.1.0`.

### Changer l'icône

Le dessin est dans `outils/icones.py`. Après modification :

```bash
.venv/bin/pip install resvg-py pillow
.venv/bin/python outils/icones.py
```

Sur macOS, le script produit les trois formats. Sur les autres systèmes, il ne régénère pas `icone.icns`. Pense aussi à mettre à jour le petit logo de `squama/ui/index.html`.

### Ajouter un module externe (ex. pygame)

Toute la bibliothèque standard est incluse. Pour un module externe, il suffit de l'installer (`pip install pygame`), puis de l'ajouter à `MODULES_SUPPLEMENTAIRES` dans `build.py`. Il faut aussi l'ajouter à `MODULES_CONNUS` dans `squama/interface.py` pour la complétion, et mettre à jour le conseil de `_module_introuvable` dans `erreurs.py`.
