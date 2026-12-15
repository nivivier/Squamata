"""Génère les icônes de l'application à partir d'un seul dessin.

    .venv/bin/pip install resvg-py pillow
    .venv/bin/python outils/icones.py

Produit dans squama/ressources/ :
  - icone.icns  (macOS, via l'outil iconutil de macOS)
  - icone.ico   (Windows)
  - icone.png   (Linux et fenêtre)
  - icone.svg   (dessin source, version pleine)
  - fichier.ico, fichier.icns, fichier.png : icône des fichiers .py ouverts avec
    Squama (une feuille avec le logo dedans)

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
SORTIE = os.path.join(RACINE, "squama", "ressources")

# Le serpent en « S » du logo, dessiné dans un carré de 32 × 32 : corps à épaisseur variable
# (tête, cou fin, queue en pointe), œil vide (un trou où l'on voit le fond), corps légèrement
# modelé et ombre très légère.
# Tracé calculé à part (S lissé à épaisseur variable) et recopié tel quel.
SERPENT = """
  <defs><filter id="porte" x="-20%" y="-20%" width="140%" height="140%"><feDropShadow dx="0" dy="0.32" stdDeviation="0.35" flood-color="#04342c" flood-opacity="0.16"/></filter></defs><defs><linearGradient id="modele" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff"/><stop offset="1" stop-color="#d9f3ec"/></linearGradient></defs><defs><mask id="oeil" maskUnits="userSpaceOnUse" x="0" y="0" width="32" height="32"><rect width="32" height="32" fill="#fff"/><circle cx="20.293" cy="8.261" r="1.05" fill="#000"/></mask></defs><g transform="translate(.2 .8)" mask="url(#oeil)"><path filter="url(#porte)" d="M21.879 11.305C22.209 11.089 22.528 10.63 22.659 10.329C22.79 10.027 22.703 9.76 22.663 9.495C22.624 9.23 22.529 8.98 22.421 8.738C22.313 8.497 22.173 8.263 22.017 8.045C21.861 7.828 21.679 7.622 21.486 7.434C21.293 7.247 21.078 7.076 20.857 6.923C20.636 6.77 20.398 6.634 20.158 6.514C19.918 6.394 19.67 6.286 19.418 6.202C19.165 6.117 18.904 6.06 18.644 6.007C18.385 5.953 18.124 5.907 17.863 5.879C17.602 5.851 17.339 5.838 17.078 5.838C16.818 5.837 16.558 5.852 16.302 5.875C16.046 5.897 15.793 5.933 15.542 5.972C15.292 6.012 15.046 6.06 14.801 6.111C14.557 6.163 14.316 6.22 14.076 6.282C13.836 6.344 13.598 6.41 13.361 6.485C13.124 6.56 12.889 6.64 12.656 6.731C12.423 6.823 12.191 6.922 11.963 7.035C11.736 7.148 11.51 7.271 11.292 7.408C11.073 7.545 10.858 7.695 10.652 7.859C10.447 8.023 10.246 8.201 10.059 8.393C9.872 8.586 9.693 8.792 9.531 9.012C9.368 9.231 9.216 9.465 9.084 9.71C8.952 9.954 8.834 10.213 8.739 10.479C8.644 10.745 8.566 11.024 8.513 11.307C8.461 11.59 8.428 11.883 8.423 12.177C8.418 12.47 8.437 12.772 8.483 13.067C8.53 13.362 8.604 13.661 8.702 13.947C8.8 14.232 8.928 14.515 9.073 14.779C9.219 15.042 9.392 15.296 9.576 15.529C9.759 15.762 9.964 15.978 10.173 16.175C10.382 16.372 10.605 16.549 10.827 16.711C11.05 16.873 11.28 17.015 11.507 17.146C11.735 17.277 11.965 17.391 12.191 17.497C12.418 17.603 12.644 17.695 12.867 17.782C13.09 17.868 13.312 17.944 13.53 18.016C13.748 18.087 13.964 18.151 14.177 18.212C14.39 18.273 14.6 18.327 14.808 18.381C15.015 18.434 15.22 18.483 15.421 18.531C15.623 18.579 15.821 18.624 16.016 18.669C16.211 18.715 16.403 18.758 16.591 18.802C16.778 18.846 16.962 18.89 17.14 18.935C17.318 18.98 17.492 19.025 17.657 19.072C17.823 19.119 17.984 19.166 18.134 19.216C18.284 19.266 18.428 19.317 18.559 19.369C18.691 19.421 18.813 19.475 18.922 19.529C19.032 19.582 19.13 19.637 19.217 19.691C19.303 19.746 19.377 19.8 19.442 19.855C19.507 19.91 19.561 19.964 19.607 20.021C19.654 20.079 19.692 20.137 19.723 20.201C19.754 20.264 19.778 20.331 19.794 20.403C19.81 20.476 19.82 20.553 19.82 20.634C19.821 20.715 19.814 20.801 19.797 20.887C19.78 20.974 19.755 21.065 19.72 21.154C19.684 21.244 19.64 21.335 19.586 21.425C19.532 21.515 19.468 21.605 19.395 21.694C19.321 21.782 19.238 21.87 19.145 21.956C19.053 22.041 18.95 22.126 18.839 22.207C18.728 22.288 18.607 22.367 18.48 22.442C18.352 22.517 18.215 22.589 18.073 22.656C17.931 22.724 17.781 22.787 17.627 22.845C17.473 22.904 17.312 22.957 17.148 23.005C16.985 23.053 16.817 23.096 16.646 23.132C16.476 23.169 16.302 23.2 16.127 23.225C15.952 23.25 15.775 23.268 15.596 23.28C15.418 23.293 15.237 23.299 15.056 23.298C14.875 23.297 14.693 23.29 14.51 23.276C14.327 23.263 14.143 23.242 13.959 23.216C13.775 23.189 13.59 23.156 13.405 23.117C13.22 23.078 13.035 23.032 12.85 22.981C12.666 22.93 12.481 22.873 12.297 22.811C12.114 22.749 11.93 22.681 11.748 22.609C11.566 22.536 11.384 22.458 11.204 22.376C11.024 22.293 10.844 22.206 10.666 22.114C10.489 22.023 10.312 21.927 10.137 21.827C9.962 21.728 9.788 21.624 9.615 21.517C9.443 21.41 9.272 21.298 9.102 21.185C8.932 21.071 8.764 20.954 8.597 20.835C8.429 20.716 8.249 20.583 8.097 20.471C7.944 20.359 7.765 20.225 7.682 20.163L7.6 20.1L7.665 20.181C7.731 20.261 7.874 20.434 7.997 20.58C8.12 20.726 8.265 20.898 8.402 21.055C8.539 21.213 8.677 21.369 8.819 21.523C8.96 21.677 9.104 21.83 9.252 21.98C9.399 22.13 9.55 22.278 9.704 22.423C9.858 22.568 10.016 22.71 10.177 22.849C10.338 22.988 10.503 23.125 10.671 23.257C10.84 23.389 11.012 23.519 11.188 23.643C11.364 23.768 11.544 23.89 11.728 24.006C11.913 24.122 12.101 24.235 12.293 24.341C12.485 24.448 12.681 24.55 12.881 24.646C13.082 24.742 13.286 24.833 13.494 24.916C13.702 25 13.915 25.077 14.13 25.147C14.346 25.217 14.565 25.281 14.787 25.336C15.009 25.391 15.235 25.439 15.462 25.478C15.69 25.518 15.92 25.549 16.151 25.572C16.383 25.595 16.616 25.61 16.851 25.615C17.086 25.621 17.323 25.618 17.56 25.604C17.798 25.591 18.037 25.568 18.276 25.533C18.516 25.498 18.757 25.453 18.996 25.394C19.236 25.334 19.477 25.263 19.715 25.174C19.952 25.086 20.19 24.984 20.421 24.863C20.652 24.743 20.881 24.606 21.099 24.45C21.316 24.295 21.53 24.121 21.727 23.929C21.924 23.738 22.112 23.527 22.28 23.301C22.447 23.076 22.601 22.831 22.731 22.576C22.86 22.32 22.972 22.048 23.056 21.769C23.139 21.49 23.201 21.196 23.233 20.902C23.265 20.608 23.27 20.302 23.245 20.003C23.22 19.703 23.165 19.397 23.082 19.106C23 18.814 22.884 18.523 22.749 18.253C22.613 17.983 22.446 17.723 22.268 17.485C22.09 17.248 21.887 17.027 21.681 16.828C21.475 16.628 21.252 16.449 21.032 16.286C20.811 16.122 20.582 15.98 20.357 15.847C20.132 15.715 19.904 15.601 19.681 15.493C19.457 15.385 19.234 15.291 19.015 15.201C18.795 15.111 18.578 15.031 18.364 14.955C18.15 14.878 17.939 14.808 17.731 14.74C17.522 14.673 17.317 14.61 17.114 14.549C16.912 14.487 16.712 14.429 16.516 14.372C16.319 14.315 16.125 14.26 15.936 14.205C15.746 14.15 15.559 14.097 15.378 14.043C15.196 13.99 15.017 13.937 14.845 13.883C14.673 13.83 14.504 13.776 14.344 13.722C14.183 13.668 14.027 13.613 13.881 13.558C13.735 13.502 13.595 13.446 13.466 13.389C13.337 13.333 13.216 13.276 13.106 13.219C12.996 13.162 12.897 13.104 12.806 13.047C12.716 12.99 12.637 12.934 12.565 12.876C12.493 12.818 12.43 12.761 12.374 12.7C12.317 12.639 12.268 12.577 12.225 12.509C12.181 12.441 12.144 12.369 12.112 12.29C12.081 12.212 12.056 12.127 12.038 12.037C12.021 11.948 12.01 11.851 12.008 11.752C12.007 11.652 12.013 11.547 12.028 11.442C12.044 11.336 12.069 11.227 12.104 11.119C12.139 11.012 12.183 10.903 12.238 10.796C12.293 10.69 12.357 10.583 12.431 10.481C12.506 10.379 12.59 10.278 12.684 10.183C12.777 10.088 12.881 9.995 12.992 9.91C13.103 9.824 13.224 9.742 13.351 9.669C13.478 9.596 13.613 9.528 13.753 9.47C13.894 9.412 14.041 9.361 14.191 9.322C14.341 9.283 14.498 9.253 14.654 9.237C14.81 9.22 14.97 9.215 15.128 9.222C15.285 9.229 15.444 9.25 15.598 9.28C15.752 9.31 15.904 9.353 16.052 9.401C16.199 9.449 16.342 9.507 16.481 9.568C16.62 9.628 16.755 9.695 16.886 9.762C17.018 9.828 17.145 9.899 17.271 9.969C17.398 10.038 17.524 10.109 17.645 10.18C17.766 10.252 17.882 10.324 17.997 10.399C18.112 10.474 18.221 10.554 18.335 10.629C18.449 10.704 18.56 10.777 18.68 10.847C18.799 10.918 18.92 10.984 19.052 11.052C19.185 11.119 19.32 11.185 19.476 11.253C19.632 11.32 19.787 11.394 19.988 11.456C20.188 11.519 20.366 11.653 20.681 11.628C20.996 11.603 21.549 11.522 21.879 11.305Z" fill="url(#modele)"/></g>"""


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
    {filtre}
  </defs>
  <g {'filter="url(#ombre)"' if ombre else ''}>
    <rect x="{marge}" y="{marge}" width="{cote}" height="{cote}" rx="{rayon}" fill="url(#fond)"/>
    <rect x="{marge}" y="{marge}" width="{cote}" height="{cote}" rx="{rayon}" fill="url(#reflet)"/>
  </g>
  <g transform="translate({marge} {marge}) scale({echelle})">{SERPENT}</g>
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
