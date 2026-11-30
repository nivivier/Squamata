"""Génère les icônes de l'application à partir d'un seul dessin.

    .venv/bin/pip install resvg-py pillow
    .venv/bin/python outils/icones.py

Produit dans squamata/ressources/ :
  - icone.icns  (macOS, via l'outil iconutil de macOS)
  - icone.ico   (Windows)
  - icone.png   (Linux et fenêtre)
  - icone.svg   (dessin source, version pleine)
  - fichier.ico, fichier.icns, fichier.png : icône des fichiers .py ouverts avec
    Squamata (une feuille avec le logo dedans)

Les fichiers produits sont gardés dans le dépôt : ce script ne sert que si
l'on veut changer le dessin.
"""

import io
import os
import shutil
import subprocess
import sys
import tempfile

import resvg_py
from PIL import Image

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SORTIE = os.path.join(RACINE, "squamata", "ressources")

# Le serpent en « S » du logo, dessiné dans un carré de 32 × 32.
SERPENT = """
  <path d="M21.5 9.5c-1.6-1.4-3.6-2-5.6-2-3.4 0-5.9 1.9-5.9 4.6 0 5.7 11.8 3.1 11.8 8.3 0 2.6-2.5 4.1-5.8 4.1-2.3 0-4.4-.8-6-2.3"
        fill="none" stroke="#ffffff" stroke-width="2.7" stroke-linecap="round" stroke-linejoin="round"/>
  <circle cx="21.6" cy="9.6" r="1.75" fill="#ffffff"/>
  <circle cx="21.85" cy="9.35" r="0.75" fill="#0a6f91"/>
"""


def dessin(marge, ombre):
    """SVG 1024 × 1024. marge : espace autour du carré (macOS en demande ~100 px)."""
    cote = 1024 - 2 * marge
    rayon = cote * 0.225
    echelle = cote / 32
    filtre = """<filter id="ombre" x="-20%" y="-20%" width="140%" height="140%">
        <feDropShadow dx="0" dy="12" stdDeviation="14" flood-color="#000" flood-opacity="0.28"/></filter>""" if ombre else ""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024" width="1024" height="1024">
  <defs>
    <linearGradient id="fond" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#3ee0a1"/><stop offset="1" stop-color="#0784b5"/>
    </linearGradient>
    <linearGradient id="reflet" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#ffffff" stop-opacity="0.22"/><stop offset="0.5" stop-color="#ffffff" stop-opacity="0"/>
    </linearGradient>
    <filter id="relief" x="-10%" y="-10%" width="120%" height="120%">
      <feDropShadow dx="0" dy="0.35" stdDeviation="0.35" flood-color="#04394f" flood-opacity="0.35"/>
    </filter>
    {filtre}
  </defs>
  <g {'filter="url(#ombre)"' if ombre else ''}>
    <rect x="{marge}" y="{marge}" width="{cote}" height="{cote}" rx="{rayon}" fill="url(#fond)"/>
    <rect x="{marge}" y="{marge}" width="{cote}" height="{cote}" rx="{rayon}" fill="url(#reflet)"/>
  </g>
  <g transform="translate({marge} {marge}) scale({echelle})" filter="url(#relief)">{SERPENT}</g>
</svg>"""


def dessin_fichier(ombre):
    """Icône des fichiers .py : une feuille au coin plié, avec le logo dedans."""
    pli = 230
    g, d, h, b = 170, 854, 40, 984          # bords de la feuille
    logo, cx, cy = 430, 512, 610             # taille et centre du logo
    lx, ly = cx - logo / 2, cy - logo / 2
    filtre = """<filter id="ombre" x="-20%" y="-20%" width="140%" height="140%">
        <feDropShadow dx="0" dy="10" stdDeviation="12" flood-color="#000" flood-opacity="0.25"/></filter>""" if ombre else ""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024" width="1024" height="1024">
  <defs>
    <linearGradient id="fond" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#3ee0a1"/><stop offset="1" stop-color="#0784b5"/>
    </linearGradient>
    <linearGradient id="papier" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#eef3f6"/>
    </linearGradient>
    {filtre}
  </defs>
  <g {'filter="url(#ombre)"' if ombre else ''}>
    <path d="M{g + 40} {h} H{d - pli} L{d} {h + pli} V{b - 40} Q{d} {b} {d - 40} {b} H{g + 40} Q{g} {b} {g} {b - 40} V{h + 40} Q{g} {h} {g + 40} {h} Z"
          fill="url(#papier)" stroke="#b8c4cc" stroke-width="14" stroke-linejoin="round"/>
  </g>
  <path d="M{d - pli} {h} V{h + pli - 40} Q{d - pli} {h + pli} {d - pli + 40} {h + pli} H{d}"
        fill="#dfe7ec" stroke="#b8c4cc" stroke-width="14" stroke-linejoin="round"/>
  <rect x="{lx}" y="{ly}" width="{logo}" height="{logo}" rx="{logo * 0.225}" fill="url(#fond)"/>
  <g transform="translate({lx} {ly}) scale({logo / 32})">{SERPENT}</g>
</svg>"""


def image(svg, taille):
    png = bytes(resvg_py.svg_to_bytes(svg_string=svg, width=taille, height=taille))
    return Image.open(io.BytesIO(png)).convert("RGBA")


def icns(svg, nom):
    dossier = os.path.join(tempfile.mkdtemp(), "icone.iconset")
    os.makedirs(dossier)
    for taille in (16, 32, 128, 256, 512):
        image(svg, taille).save(os.path.join(dossier, "icon_%dx%d.png" % (taille, taille)))
        image(svg, taille * 2).save(os.path.join(dossier, "icon_%dx%d@2x.png" % (taille, taille)))
    subprocess.run(["iconutil", "-c", "icns", dossier, "-o", os.path.join(SORTIE, nom)], check=True)
    shutil.rmtree(os.path.dirname(dossier))


def main():
    os.makedirs(SORTIE, exist_ok=True)
    plein = dessin(marge=0, ombre=False)          # Windows, Linux, logo
    mac = dessin(marge=100, ombre=True)           # grille des icônes macOS

    with open(os.path.join(SORTIE, "icone.svg"), "w", encoding="utf-8") as f:
        f.write(plein)
    image(plein, 512).save(os.path.join(SORTIE, "icone.png"))

    grande = image(plein, 256)
    grande.save(os.path.join(SORTIE, "icone.ico"),
                sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])

    fichier = dessin_fichier(ombre=False)
    image(fichier, 512).save(os.path.join(SORTIE, "fichier.png"))
    image(fichier, 256).save(os.path.join(SORTIE, "fichier.ico"),
                             sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])

    if sys.platform == "darwin":
        icns(mac, "icone.icns")
        icns(dessin_fichier(ombre=True), "fichier.icns")
    else:
        print("icone.icns et fichier.icns non régénérées : il faut macOS (iconutil).")
    print("Icônes écrites dans", SORTIE)


if __name__ == "__main__":
    main()
