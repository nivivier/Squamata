"""Génère les icônes de l'application à partir d'un seul dessin.

    .venv/bin/pip install resvg-py pillow
    .venv/bin/python outils/icones.py

Produit dans squamata/ressources/ :
  - icone.icns  (macOS, via l'outil iconutil de macOS)
  - icone.ico   (Windows)
  - icone.png   (Linux et fenêtre)
  - icone.svg   (dessin source, version pleine)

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
  <circle cx="21.95" cy="9.25" r="0.48" fill="#0a6f91"/>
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


def image(svg, taille):
    png = bytes(resvg_py.svg_to_bytes(svg_string=svg, width=taille, height=taille))
    return Image.open(io.BytesIO(png)).convert("RGBA")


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

    if sys.platform == "darwin":
        dossier = os.path.join(tempfile.mkdtemp(), "icone.iconset")
        os.makedirs(dossier)
        for taille in (16, 32, 128, 256, 512):
            image(mac, taille).save(os.path.join(dossier, "icon_%dx%d.png" % (taille, taille)))
            image(mac, taille * 2).save(os.path.join(dossier, "icon_%dx%d@2x.png" % (taille, taille)))
        subprocess.run(["iconutil", "-c", "icns", dossier, "-o", os.path.join(SORTIE, "icone.icns")], check=True)
        shutil.rmtree(os.path.dirname(dossier))
    else:
        print("icone.icns non régénérée : il faut macOS (iconutil).")
    print("Icônes écrites dans", SORTIE)


if __name__ == "__main__":
    main()
