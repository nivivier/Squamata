# Squamata

Un éditeur Python **simple**, **léger** et **en français**, pour apprendre à programmer au lycée.

- Nouveau / Ouvrir / Enregistrer (un seul fichier à la fois)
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

## Utiliser Squamata (élèves)

Télécharger la dernière version pour son système :

| Système | Téléchargement |
|---|---|
| Windows 10 / 11 | [Squamata-windows.zip](https://github.com/nivivier/Squamata/releases/latest/download/Squamata-windows.zip) |
| macOS | [Squamata-macos.zip](https://github.com/nivivier/Squamata/releases/latest/download/Squamata-macos.zip) |
| Linux | [Squamata-linux.tar.gz](https://github.com/nivivier/Squamata/releases/latest/download/Squamata-linux.tar.gz) |

Les versions précédentes sont dans l'onglet [*Releases*](https://github.com/nivivier/Squamata/releases).
Décompresser l'archive, puis :

- **Windows** (10 ou 11, avec WebView2, déjà présent sur ces versions) : ouvrir le dossier `Squamata` et lancer `Squamata.exe`.
  Si Windows affiche « Windows a protégé votre ordinateur », cliquer sur *Informations complémentaires* puis *Exécuter quand même*.
- **macOS** : glisser `Squamata.app` dans Applications. Au premier lancement, faire *clic droit > Ouvrir*
  (ou *Réglages Système > Confidentialité et sécurité > Ouvrir quand même*).
- **Linux** : lancer `Squamata/Squamata`. Le paquet WebKitGTK doit être installé
  (`gir1.2-webkit2-4.1` sur Debian/Ubuntu ; il l'est déjà sur la plupart des bureaux GNOME).

Ces avertissements viennent de l'absence de signature numérique payante. Ils n'apparaissent qu'une fois.

## Développer

Il faut Python 3.10 ou plus récent.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python main.py                    # lancer l'éditeur
.venv/bin/python -m unittest discover tests # lancer les tests
.venv/bin/python outils/apercu.py           # voir l'interface dans un navigateur (http://localhost:8765)
```

`outils/apercu.py` remplace Python par une fausse API : pratique pour retoucher le style sans relancer l'application.
Avec `SQUAMATA_DEBUG=1`, l'application ouvre les outils de développement du moteur web.

### Organisation du code

| Fichier | Rôle |
|---|---|
| `main.py` | Point d'entrée (éditeur, ou exécution d'un programme élève avec `--executer`) |
| `squamata/interface.py` | Fenêtre pywebview et pont Python ↔ interface (fichiers, exécution, réglages) |
| `squamata/ui/index.html` | Structure de l'interface |
| `squamata/ui/style.css` | Apparence : couleurs des thèmes, adaptations Windows / macOS / Linux |
| `squamata/ui/app.js` | Logique de l'interface : éditeur, console, complétion, raccourcis |
| `squamata/ui/vendor/` | CodeMirror empaqueté et police JetBrains Mono (ne pas modifier à la main) |
| `squamata/executeur.py` | Lance et arrête le programme élève dans un processus séparé |
| `squamata/execution_eleve.py` | Code qui tourne dans ce processus séparé |
| `squamata/erreurs.py` | **Traduction des erreurs en français** |
| `squamata/parametres.py` | Lecture et écriture des réglages |
| `squamata/ressources/` | Icônes de l'application (.icns, .ico, .png), générées par `outils/icones.py` |
| `interface_src/` | Sert uniquement à mettre à jour CodeMirror (`npm install && npm run build`) |

### Améliorer un message d'erreur

Tout se trouve dans `squamata/erreurs.py` :

- erreurs de syntaxe : fonction `_expliquer_syntaxe()` ;
- `TypeError` et `ValueError` : listes `REGLES_TYPE` et `REGLES_VALEUR` (une expression régulière sur le message anglais de Python donne une explication et un conseil) ;
- autres erreurs : une fonction par type, déclarée dans `EXPLICATIONS`.

Ajouter un test dans `tests/test_erreurs.py` pour chaque nouveau cas.

### Construire l'application autonome

```bash
.venv/bin/pip install pyinstaller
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

Sur macOS, le script produit les trois formats. Sur les autres systèmes, il ne régénère pas `icone.icns`. Pense aussi à mettre à jour le petit logo de `squamata/ui/index.html`.

### Ajouter un module externe (ex. pygame)

Toute la bibliothèque standard est incluse. Pour un module externe, il suffit de l'installer (`pip install pygame`), puis de l'ajouter à `MODULES_SUPPLEMENTAIRES` dans `build.py`. Il faut aussi l'ajouter à `MODULES_CONNUS` dans `squamata/interface.py` pour la complétion, et mettre à jour le conseil de `_module_introuvable` dans `erreurs.py`.
