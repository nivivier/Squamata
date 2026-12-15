"""Traduction des erreurs Python en explications simples, en français.

Fonction principale : expliquer(exc, fichier) -> dict.

Pour ajouter ou améliorer une explication :
  - erreurs de syntaxe : voir _expliquer_syntaxe() ;
  - erreurs d'exécution : chaque type d'erreur a sa fonction _xxx(), et les
    messages de TypeError / ValueError sont reconnus grâce aux listes
    REGLES_TYPE et REGLES_VALEUR (une expression régulière -> une explication).
Chaque explication renvoie (explication, conseil). Le conseil peut être None.
"""

import ast
import builtins
import difflib
import keyword
import linecache
import os
import re
import sys

# ---------------------------------------------------------------------------
# Vocabulaire
# ---------------------------------------------------------------------------

NOMS_TYPES = {
    "int": "un nombre entier (int)",
    "float": "un nombre à virgule (float)",
    "complex": "un nombre complexe (complex)",
    "str": "un texte (str)",
    "bool": "un booléen (bool)",
    "list": "une liste (list)",
    "tuple": "un tuple (tuple)",
    "dict": "un dictionnaire (dict)",
    "set": "un ensemble (set)",
    "NoneType": "None (la valeur « rien »)",
    "function": "une fonction",
    "builtin_function_or_method": "une fonction",
    "method": "une méthode",
    "module": "un module",
    "range": "un range",
    "type": "un type",
}

# Noms souvent utilisés sans avoir importé leur module.
IMPORTS_OUBLIES = {
    "sqrt": "math", "pi": "math", "cos": "math", "sin": "math", "tan": "math",
    "floor": "math", "ceil": "math", "exp": "math", "log": "math", "fabs": "math",
    "radians": "math", "degrees": "math", "gcd": "math", "factorial": "math",
    "randint": "random", "random": "random", "choice": "random",
    "shuffle": "random", "uniform": "random", "randrange": "random", "sample": "random",
    "sleep": "time", "time": "time",
    "forward": "turtle", "left": "turtle", "right": "turtle", "goto": "turtle",
    "penup": "turtle", "pendown": "turtle", "circle": "turtle", "color": "turtle",
    "mean": "statistics", "median": "statistics",
}

CATEGORIES = [
    (IndentationError, "Erreur d'indentation"),
    (SyntaxError, "Erreur de syntaxe"),
    (UnboundLocalError, "Variable locale sans valeur"),
    (NameError, "Nom inconnu"),
    (ModuleNotFoundError, "Module introuvable"),
    (ImportError, "Problème d'importation"),
    (AttributeError, "Attribut ou méthode inconnu"),
    (UnicodeError, "Problème d'encodage"),
    (TypeError, "Erreur de type"),
    (ValueError, "Valeur incorrecte"),
    (IndexError, "Indice hors limites"),
    (KeyError, "Clé introuvable"),
    (ZeroDivisionError, "Division par zéro"),
    (RecursionError, "Récursion infinie"),
    (FileNotFoundError, "Fichier introuvable"),
    (PermissionError, "Accès refusé"),
    (OSError, "Erreur de fichier ou du système"),
    (OverflowError, "Nombre trop grand"),
    (AssertionError, "Vérification échouée"),
    (EOFError, "Saisie manquante"),
    (MemoryError, "Mémoire insuffisante"),
]


def nom_type(nom):
    return NOMS_TYPES.get(nom, "un objet de type « %s »" % nom)


def _proche(nom, candidats):
    """Nom le plus ressemblant parmi les candidats (faute de frappe probable)."""
    candidats = {c for c in candidats if c and not c.startswith("_") and c != nom}
    for c in candidats:
        if c.lower() == nom.lower():
            return c
    trouves = difflib.get_close_matches(nom, candidats, n=1, cutoff=0.7)
    return trouves[0] if trouves else None


def _conseil_suggestion(nom, candidats):
    s = _proche(nom, candidats)
    return "Tu voulais peut-être écrire « %s » ?" % s if s else None


def _modules_standards():
    noms = getattr(sys, "stdlib_module_names", None)
    if noms:
        return {n for n in noms if not n.startswith("_")}
    return {"math", "random", "turtle", "time", "datetime", "string", "os", "sys",
            "json", "csv", "statistics", "itertools", "collections", "tkinter",
            "fractions", "decimal", "copy", "re", "calendar", "functools"}


def _fichier_masque(nom_module, dossier):
    """Vrai si un fichier de l'élève porte le même nom qu'un module de Python."""
    module = sys.modules.get(nom_module)
    fichier = getattr(module, "__file__", None)
    if fichier and os.path.dirname(os.path.abspath(fichier)) == dossier:
        return True
    return nom_module in _modules_standards() and os.path.exists(
        os.path.join(dossier, nom_module + ".py"))


def _conseil_masque(nom_module):
    return ("Ton dossier contient un fichier « %s.py » : il porte le même nom que le "
            "module « %s » de Python, et Python l'utilise à la place du vrai module. "
            "Renomme ton fichier (par exemple « mon_%s.py »)." % (nom_module, nom_module, nom_module))


# ---------------------------------------------------------------------------
# Erreurs de syntaxe (détectées avant l'exécution)
# ---------------------------------------------------------------------------

PARENTHESES = {"(": ")", "[": "]", "{": "}"}
NOMS_PARENTHESES = {
    "(": "La parenthèse « ( »", ")": "La parenthèse « ) »",
    "[": "Le crochet « [ »", "]": "Le crochet « ] »",
    "{": "L'accolade « { »", "}": "L'accolade « } »",
}

CARACTERES_INTERDITS = {
    "2019": "une apostrophe typographique ’ (au lieu de l'apostrophe droite ')",
    "2018": "une apostrophe typographique ‘ (au lieu de l'apostrophe droite ')",
    "201C": "un guillemet typographique “ (au lieu du guillemet droit \")",
    "201D": "un guillemet typographique ” (au lieu du guillemet droit \")",
    "00AB": "un guillemet français « (au lieu du guillemet droit \")",
    "00BB": "un guillemet français » (au lieu du guillemet droit \")",
    "00A0": "une espace insécable (souvent tapée avec Alt+Espace ou Option+Espace)",
    "202F": "une espace fine insécable",
    "2013": "un tiret long – (au lieu du signe moins -)",
    "2014": "un tiret long — (au lieu du signe moins -)",
    "00D7": "le signe × (en Python, la multiplication s'écrit *)",
    "00F7": "le signe ÷ (en Python, la division s'écrit /)",
}

DEBUT_BLOC = r"(if|elif|else|for|while|def|class|try|except|finally|with)\b"


def _sans_commentaire(ligne):
    """Retire le commentaire # d'une ligne (en ignorant les # dans les textes)."""
    guillemet = None
    for i, c in enumerate(ligne):
        if guillemet:
            if c == guillemet:
                guillemet = None
        elif c in "'\"":
            guillemet = c
        elif c == "#":
            return ligne[:i]
    return ligne


def _parenthese_non_fermee(lignes):
    """Cherche la dernière parenthèse/crochet/accolade jamais fermé(e).

    Renvoie (caractère, numéro de ligne) ou None.
    """
    pile = []
    guillemet = None
    for num, ligne in enumerate(lignes, start=1):
        i = 0
        while i < len(ligne):
            c = ligne[i]
            if guillemet:
                if ligne.startswith(guillemet, i):
                    i += len(guillemet)
                    guillemet = None
                    continue
                if c == "\\":
                    i += 1
            elif c == "#":
                break
            elif c in "'\"":
                guillemet = c * 3 if ligne.startswith(c * 3, i) else c
                i += len(guillemet)
                continue
            elif c in PARENTHESES:
                pile.append((c, num))
            elif c in ")]}":
                if pile and PARENTHESES[pile[-1][0]] == c:
                    pile.pop()
            i += 1
        if guillemet and len(guillemet) == 1:
            guillemet = None  # un texte simple s'arrête à la fin de la ligne
    return pile[-1] if pile else None


def _expliquer_syntaxe(exc, lignes):
    """Renvoie (explication, conseil, ligne_corrigée_ou_None)."""
    msg = exc.msg or ""
    m = msg.lower()
    texte = (exc.text or "").rstrip("\n")
    code = _sans_commentaire(texte).strip()

    # --- Indentation -----------------------------------------------------
    if isinstance(exc, TabError) or "inconsistent use of tabs" in m:
        return ("Cette ligne mélange des tabulations et des espaces pour le décalage.",
                "Utilise uniquement des espaces (la touche Tab de Squama insère 4 espaces). "
                "Efface le décalage de la ligne et refais-le.", None)
    if isinstance(exc, IndentationError):
        if "expected an indented block" in m:
            return ("Python attendait un bloc de code décalé vers la droite (indenté) ici.",
                    "Après une ligne qui se termine par « : » (if, for, while, def...), "
                    "les lignes du bloc doivent être décalées de 4 espaces.", None)
        if "unexpected indent" in m:
            return ("Cette ligne est décalée vers la droite alors qu'elle ne devrait pas l'être.",
                    "Supprime les espaces au début de la ligne pour l'aligner avec la ligne du dessus.",
                    None)
        if "unindent does not match" in m:
            return ("Le décalage de cette ligne ne correspond à aucun bloc au-dessus.",
                    "Aligne-la exactement avec le bloc auquel elle appartient "
                    "(le même nombre d'espaces au début de la ligne).", None)
        return ("Le décalage (indentation) de cette ligne est incorrect.",
                "Chaque bloc doit être décalé de 4 espaces par rapport à la ligne qui le contient.",
                None)

    # --- Caractères interdits --------------------------------------------
    r = re.search(r"U\+([0-9A-Fa-f]{4,6})", msg)
    if r and ("invalid character" in m or "non-printable" in m):
        code_car = r.group(1).upper()
        quoi = CARACTERES_INTERDITS.get(code_car, "un caractère que Python ne comprend pas (U+%s)" % code_car)
        return ("Cette ligne contient %s." % quoi,
                "Efface ce caractère et retape-le directement au clavier. Attention aux "
                "textes copiés depuis un traitement de texte ou une page web.", None)

    # --- Textes (guillemets) ---------------------------------------------
    if "triple-quoted" in m:
        return ("Un texte commencé par trois guillemets (\"\"\" ou ''') n'est jamais fermé.",
                "Ajoute les trois mêmes guillemets à la fin du texte.", None)
    if "unterminated string" in m or "eol while scanning" in m:
        return ("Un texte (entre guillemets) n'est pas fermé sur cette ligne.",
                "Un texte doit commencer et finir par le même guillemet : \"Bonjour\" ou 'Bonjour'.",
                None)

    # --- Parenthèses -----------------------------------------------------
    r = re.search(r"'(.)' was never closed", msg)
    if r:
        return ("%s ouverte ici n'est jamais fermée." % NOMS_PARENTHESES.get(r.group(1), r.group(1)),
                "Ajoute le symbole fermant (%s) au bon endroit." % PARENTHESES.get(r.group(1), "?"), None)
    r = re.search(r"closing parenthesis '(.)' does not match opening parenthesis '(.)'", msg)
    if r:
        return ("%s ne correspond pas à %s ouverte avant."
                % (NOMS_PARENTHESES.get(r.group(1), r.group(1)),
                   NOMS_PARENTHESES.get(r.group(2), r.group(2)).lower()),
                "Chaque ( se ferme avec ), chaque [ avec ] et chaque { avec }.", None)
    r = re.search(r"unmatched '(.)'", msg)
    if r:
        return ("%s est fermée en trop : elle n'a jamais été ouverte." % NOMS_PARENTHESES.get(r.group(1), r.group(1)),
                "Compte les parenthèses : il doit y avoir autant d'ouvrantes que de fermantes.", None)
    if "unexpected eof" in m or "was never closed" in m:
        trouve = _parenthese_non_fermee(lignes)
        if trouve:
            return ("%s n'est jamais fermée." % NOMS_PARENTHESES[trouve[0]],
                    "Ajoute le symbole fermant (%s) au bon endroit." % PARENTHESES[trouve[0]], trouve[1])
        return ("Le programme s'arrête alors qu'une instruction n'est pas terminée.",
                "Vérifie les parenthèses, crochets et guillemets : sont-ils tous fermés ?", None)

    # --- Messages précis de Python ---------------------------------------
    if "missing parentheses in call to 'print'" in m:
        return ("print est une fonction : ce qu'on veut afficher doit être entre parenthèses.",
                "Écris par exemple : print(\"Bonjour\")", None)
    if "maybe you meant '=='" in m or ("cannot assign to" in m and "==" in m):
        return ("Le signe = sert à donner une valeur à une variable, pas à comparer.",
                "Pour comparer deux valeurs, utilise == (par exemple : if x == 3:).", None)
    # « else » ne prend jamais de condition (avant « expected ':' », que Python donne aussi ici).
    if re.match(r"else\s+if\b", code):
        return ("« else if » n'existe pas en Python.", "Écris « elif » à la place.", None)
    if re.match(r"else\b\s*[^\s:]", code):
        return ("else ne prend pas de condition : il s'applique dans tous les autres cas.",
                "Pour tester une autre condition, écris elif (par exemple : elif x == 1:). "
                "Sinon, écris simplement else: sans rien entre else et les deux-points.", None)
    if "expected ':'" in m:
        return ("Il manque les deux-points « : » à la fin de cette ligne.",
                "Les lignes qui commencent par if, elif, else, for, while, def ou class "
                "se terminent toujours par « : ».", None)
    if "invalid decimal literal" in m or "invalid digit" in m:
        return ("Un nombre est collé à des lettres.",
                "Un nom de variable ne peut pas commencer par un chiffre. Et pour multiplier, "
                "il faut écrire le signe * (2*x et non 2x).", None)
    if "perhaps you forgot a comma" in m:
        return ("Python pense qu'il manque une virgule entre deux éléments.",
                "Sépare les valeurs par des virgules, par exemple : print(\"Age :\", age)", None)
    if "'return' outside function" in m:
        return ("return est utilisé en dehors d'une fonction.",
                "return ne peut être utilisé qu'à l'intérieur d'une fonction (def). "
                "Vérifie le décalage de cette ligne.", None)
    if "'break' outside loop" in m or "'continue' not properly in loop" in m or "'continue' outside loop" in m:
        return ("break ou continue est utilisé en dehors d'une boucle.",
                "Ces mots ne fonctionnent qu'à l'intérieur d'une boucle for ou while. "
                "Vérifie le décalage de cette ligne.", None)
    if "positional argument follows keyword argument" in m:
        return ("Dans l'appel de fonction, une valeur simple est placée après une valeur nommée (nom=valeur).",
                "Mets d'abord les valeurs simples, puis les valeurs nommées : print(a, b, sep=\"-\")", None)
    if "expected 'except' or 'finally'" in m:
        return ("Un bloc try: doit être suivi d'un bloc except: (ou finally:).",
                "Ajoute un bloc except: aligné avec le try:.", None)
    if "cannot assign to" in m:
        return ("À gauche du signe =, il doit y avoir un nom de variable.",
                "Écris la variable à gauche et le calcul à droite : resultat = a + b "
                "(et non a + b = resultat).", None)

    # --- « invalid syntax » : on essaie de deviner -----------------------
    trouve = _parenthese_non_fermee(lignes[: (exc.lineno or 1) - 1])
    if trouve:
        return ("%s ouverte à la ligne %d n'est jamais fermée." % (NOMS_PARENTHESES[trouve[0]], trouve[1]),
                "Ajoute le symbole fermant (%s) à la fin de l'instruction." % PARENTHESES[trouve[0]],
                trouve[1])
    if re.match(r"(if|elif|while)\b", code) and re.search(r"(?<![=!<>])=(?!=)", code):
        return ("Le signe = sert à donner une valeur à une variable, pas à comparer.",
                "Pour comparer deux valeurs, utilise == (par exemple : if x == 3:).", None)
    if re.match(DEBUT_BLOC, code) and not code.endswith(":"):
        return ("Il manque probablement les deux-points « : » à la fin de cette ligne.",
                "Les lignes qui commencent par if, elif, else, for, while, def ou class "
                "se terminent toujours par « : ».", None)
    if code.count('"') % 2 == 1 or ('"' not in code and code.count("'") % 2 == 1):
        return ("Un texte (entre guillemets) n'est pas fermé sur cette ligne.",
                "Un texte doit commencer et finir par le même guillemet : \"Bonjour\" ou 'Bonjour'.",
                None)
    mot = re.match(r"([A-Za-z_]\w*)", code)
    if mot and mot.group(1) not in keyword.kwlist:
        s = _proche(mot.group(1), keyword.kwlist)
        if s:
            return ("Python ne comprend pas cette ligne.",
                    "Tu voulais peut-être écrire le mot-clé « %s » ?" % s, None)
    return ("Python ne comprend pas cette ligne : elle n'est pas écrite selon les règles du langage.",
            "Vérifie les deux-points « : » en fin de ligne, les parenthèses, les guillemets, "
            "les virgules... et regarde aussi la ligne juste au-dessus.", None)


# ---------------------------------------------------------------------------
# Erreurs d'exécution
# ---------------------------------------------------------------------------

def _nom_inconnu(exc, cadre, dossier):
    msg = str(exc)
    r = re.search(r"'(\w+)'", msg)
    nom = getattr(exc, "name", None) or (r.group(1) if r else "?")
    explication = "« %s » n'existe pas : Python ne connaît aucune variable ou fonction avec ce nom." % nom
    if nom in IMPORTS_OUBLIES:
        module = IMPORTS_OUBLIES[nom]
        return explication, ("« %s » vient du module %s. Ajoute en haut du programme : "
                             "from %s import %s" % (nom, module, module, nom))
    candidats = list(dir(builtins)) + keyword.kwlist
    if cadre is not None:
        candidats += list(cadre.f_locals) + list(cadre.f_globals)
    conseil = _conseil_suggestion(nom, candidats)
    if conseil is None:
        conseil = ("Vérifie l'orthographe (les majuscules comptent). Si c'est une variable, elle doit "
                   "recevoir une valeur (avec =) avant d'être utilisée. Si c'est un texte, "
                   "mets-le entre guillemets : \"%s\"." % nom)
    return explication, conseil


def _locale_sans_valeur(exc, cadre, dossier):
    r = re.search(r"'(\w+)'", str(exc))
    nom = r.group(1) if r else "?"
    return ("La variable « %s » est utilisée dans la fonction avant d'y avoir reçu une valeur." % nom,
            "Si « %s » est créée en dehors de la fonction, le mieux est de la donner en paramètre "
            "à la fonction et d'utiliser return. Sinon, ajoute « global %s » au début de la fonction."
            % (nom, nom))


def _module_introuvable(exc, cadre, dossier):
    nom = getattr(exc, "name", None) or "?"
    racine = nom.split(".")[0]
    conseil = _conseil_suggestion(racine, _modules_standards())
    if conseil is None:
        conseil = ("Vérifie l'orthographe du nom. Seuls les modules standards de Python sont "
                   "disponibles dans Squama (math, random, turtle, time...).")
    return "Le module « %s » n'existe pas ou n'est pas disponible." % nom, conseil


def _importation(exc, cadre, dossier):
    msg = str(exc)
    r = re.search(r"cannot import name '(\w+)' from '([\w.]+)'", msg)
    if r:
        nom, module = r.group(1), r.group(2)
        if _fichier_masque(module, dossier) or "partially initialized" in msg:
            return ("Impossible d'importer « %s » depuis « %s »." % (nom, module), _conseil_masque(module))
        conseil = _conseil_suggestion(nom, dir(sys.modules.get(module)) if module in sys.modules else [])
        return ("Le module « %s » ne contient rien qui s'appelle « %s »." % (module, nom),
                conseil or "Vérifie l'orthographe (les majuscules comptent).")
    return "L'importation a échoué : %s" % msg, None


def _attribut(exc, cadre, dossier):
    msg = str(exc)
    nom = getattr(exc, "name", None)
    r = re.search(r"module '([\w.]+)' has no attribute '(\w+)'", msg)
    if r:
        module, nom = r.group(1), r.group(2)
        if _fichier_masque(module, dossier) or "partially initialized" in msg:
            return ("Le module « %s » ne contient pas « %s »." % (module, nom), _conseil_masque(module))
        conseil = _conseil_suggestion(nom, dir(sys.modules.get(module)) if module in sys.modules else [])
        return ("Le module « %s » ne contient rien qui s'appelle « %s »." % (module, nom),
                conseil or "Vérifie l'orthographe (les majuscules comptent).")
    r = re.search(r"'(\w+)' object has no attribute '(\w+)'", msg) or \
        re.search(r"type object '(\w+)' has no attribute '(\w+)'", msg)
    if r:
        type_nom, nom = r.group(1), r.group(2)
        if type_nom == "NoneType":
            conseil = ("Ta variable vaut None. Souvent, c'est parce qu'une fonction ne renvoie rien "
                       "(pas de return), ou parce que tu as écrit liste = liste.append(x) : "
                       "append, sort, reverse... modifient la liste et renvoient None. "
                       "Écris simplement liste.append(x).")
        else:
            objet = getattr(exc, "obj", None)
            if objet is None:
                objet = getattr(builtins, type_nom, None)
            conseil = _conseil_suggestion(nom, dir(objet)) if objet is not None else None
            conseil = conseil or "Vérifie l'orthographe, ou le type de la valeur avec print(type(...))."
        return ("%s n'a pas d'attribut ou de méthode « %s »." % (nom_type(type_nom).capitalize(), nom),
                conseil)
    return "Attribut inconnu : %s" % (nom or msg), None


def _conseil_input(types):
    if "str" in types and ({"int", "float"} & set(types)):
        return ("Une des valeurs est un texte. Si elle vient de input(), transforme-la en nombre "
                "avec int() ou float() : age = int(input(\"Ton âge ? \"))")
    if "NoneType" in types:
        return ("Une des valeurs vaut None : une fonction sans return renvoie None. "
                "Vérifie que ta fonction se termine par return.")
    return "Vérifie le type de chaque valeur, par exemple avec print(type(x))."


def _arguments(nombre):
    return nombre.replace("from ", "de ").replace(" to ", " à ")


REGLES_TYPE = [
    (r"can only concatenate str \(not \"(\w+)\"\) to str",
     lambda r: ("Tu essaies de coller avec + un texte et %s." % nom_type(r.group(1)),
                "Pour afficher un nombre dans un texte, utilise str(nombre). Si le texte "
                "contient un nombre venu de input(), transforme-le avec int() ou float().")),
    (r"unsupported operand type\(s\) for (.+?): '(\w+)' and '(\w+)'",
     lambda r: ("L'opération « %s » est impossible entre %s et %s."
                % (r.group(1), nom_type(r.group(2)), nom_type(r.group(3))),
                _conseil_input([r.group(2), r.group(3)]))),
    (r"bad operand type for unary (.+?): '(\w+)'",
     lambda r: ("L'opération « %s » est impossible sur %s." % (r.group(1), nom_type(r.group(2))),
                _conseil_input([r.group(2), "int"]))),
    (r"'(.+?)' not supported between instances of '(\w+)' and '(\w+)'",
     lambda r: ("Impossible de comparer avec « %s » %s et %s."
                % (r.group(1), nom_type(r.group(2)), nom_type(r.group(3))),
                _conseil_input([r.group(2), r.group(3)]))),
    (r"can't multiply sequence by non-int of type '(\w+)'",
     lambda r: ("Un texte ou une liste ne peut être multiplié que par un nombre entier, pas par %s."
                % nom_type(r.group(1)),
                _conseil_input(["str", "int"]) if r.group(1) == "str"
                else "Utilise int() pour obtenir un nombre entier.")),
    (r"'(\w+)' object is not callable",
     lambda r: ("Tu utilises %s comme si c'était une fonction (avec des parenthèses)." % nom_type(r.group(1)),
                "Deux causes fréquentes : un signe * oublié (écris 2*(x+1) et non 2(x+1)), ou une "
                "variable qui porte le nom d'une fonction (par exemple max = 5, puis max(...)).")),
    (r"'(\w+)' object is not subscriptable",
     lambda r: ("On ne peut pas utiliser des crochets [ ] sur %s." % nom_type(r.group(1)),
                {"NoneType": "La valeur vaut None : une fonction sans return renvoie None.",
                 "function": "Pour appeler une fonction, utilise des parenthèses ( ) et non des crochets [ ].",
                 "builtin_function_or_method": "Pour appeler une fonction, utilise des parenthèses ( ) "
                                               "et non des crochets [ ].",
                 "int": "Pour accéder aux chiffres d'un nombre, transforme-le d'abord en texte : str(n)[0]",
                 }.get(r.group(1), "Les crochets servent pour les textes, listes et dictionnaires."))),
    (r"(?:'(\w+)' object is not iterable|argument of type '(\w+)' is not iterable)",
     lambda r: ("On ne peut pas parcourir %s (avec for ou in)." % nom_type(r.group(1) or r.group(2)),
                "Pour répéter n fois, utilise range : for i in range(n):"
                if (r.group(1) or r.group(2)) in ("int", "float") else
                "for et in fonctionnent avec un texte, une liste, un range ou un dictionnaire.")),
    (r"object of type '(\w+)' has no len\(\)",
     lambda r: ("len() ne fonctionne pas avec %s." % nom_type(r.group(1)),
                "len() compte les éléments d'un texte ou d'une liste. Pour compter les chiffres "
                "d'un nombre, transforme-le en texte : len(str(n))"
                if r.group(1) in ("int", "float") else None)),
    (r"'(\w+)' object cannot be interpreted as an integer",
     lambda r: ("Python attendait un nombre entier mais a reçu %s." % nom_type(r.group(1)),
                _conseil_input(["str", "int"]) if r.group(1) == "str" else
                "Utilise int(x) ou la division entière // pour obtenir un nombre entier.")),
    (r"([\w.<>]+)\(\) takes (.+?) positional arguments? but (\d+) (?:was|were) given",
     lambda r: ("La fonction « %s » a reçu %s valeur(s) entre parenthèses, mais en attend %s."
                % (r.group(1), r.group(3), _arguments(r.group(2))),
                "Compare les valeurs données lors de l'appel avec la définition de la fonction (def).")),
    (r"([\w.<>]+)\(\) takes no arguments",
     lambda r: ("La fonction « %s » ne prend aucune valeur entre parenthèses." % r.group(1),
                "Appelle-la avec des parenthèses vides : %s()" % r.group(1))),
    (r"([\w.<>]+)\(\) missing (\d+) required (?:positional |keyword-only )?arguments?: (.+)",
     lambda r: ("Il manque %s valeur(s) pour appeler « %s » : %s."
                % (r.group(2), r.group(1), r.group(3).replace(" and ", " et ")),
                "Ajoute les valeurs manquantes entre les parenthèses lors de l'appel.")),
    (r"([\w.<>]+)\(\) got an unexpected keyword argument '(\w+)'",
     lambda r: ("La fonction « %s » n'a pas de paramètre nommé « %s »." % (r.group(1), r.group(2)),
                "Vérifie l'orthographe du nom du paramètre.")),
    (r"(\w+)(?:\(\))? expected (at most |at least )?(\d+) arguments?, got (\d+)",
     lambda r: ("« %s » accepte %s%s valeur(s), mais en a reçu %s."
                % (r.group(1), {"at most ": "au plus ", "at least ": "au moins "}.get(r.group(2), ""),
                   r.group(3), r.group(4)),
                "Pour mettre plusieurs choses dans input(), assemble d'abord le texte : "
                "input(f\"Note de {prenom} ? \")" if r.group(1) == "input" else
                "range a besoin d'au moins un nombre : range(5) donne 0, 1, 2, 3, 4 ; "
                "range(1, 6) donne 1, 2, 3, 4, 5." if r.group(1) == "range" else None)),
    # Fonctions de Python écrites en C : abs(), len(), round()…
    (r"([\w.<>]+)\(\) takes (exactly |at most |at least )?(one|\d+) (?:positional )?arguments? \((\d+) given\)",
     lambda r: ("« %s » accepte %s%s valeur(s), mais en a reçu %s."
                % (r.group(1), {"exactly ": "", "at most ": "au plus ", "at least ": "au moins "}.get(r.group(2), ""),
                   "1" if r.group(3) == "one" else r.group(3), r.group(4)),
                "Vérifie les valeurs données entre les parenthèses.")),
    (r"([\w.<>]+)\(\) missing required argument '(\w+)'",
     lambda r: ("Il manque une valeur pour appeler « %s » (le paramètre « %s »)." % r.groups(),
                "Ajoute la valeur manquante entre les parenthèses.")),
    (r"([\w.<>]+)\(\) must have at least (two|\d+) arguments",
     lambda r: ("« %s » a besoin d'au moins %s valeurs entre les parenthèses."
                % (r.group(1), "2" if r.group(2) == "two" else r.group(2)),
                "Par exemple : map(int, liste) applique int à chaque élément de la liste."
                if r.group(1) == "map" else None)),
    (r"expected str, bytes or os.PathLike object, not (\w+)",
     lambda r: ("Python attendait un nom de fichier (un texte), mais a reçu %s." % nom_type(r.group(1)),
                "Écris le nom du fichier entre guillemets, par exemple open(\"donnees.txt\").")),
    (r"(?:list|tuple|string|str) indices must be integers(?: or slices)?, not '?(\w+)'?",
     lambda r: ("Entre les crochets, il faut un nombre entier, pas %s." % nom_type(r.group(1)),
                _conseil_input(["str", "int"]) if r.group(1) == "str" else
                "Utilise int(x) ou la division entière // pour obtenir un nombre entier.")),
    (r"string indices must be integers",
     lambda r: ("Entre les crochets d'un texte, il faut un nombre entier.",
                "Les lettres d'un texte sont numérotées 0, 1, 2...")),
    (r"'(\w+)' object does not support item assignment",
     lambda r: ("On ne peut pas modifier un élément de %s." % nom_type(r.group(1)),
                {"str": "Un texte ne peut pas être modifié lettre par lettre : crée un nouveau texte.",
                 "tuple": "Un tuple ne peut pas être modifié : utilise une liste [ ] à la place."}
                .get(r.group(1)))),
    (r"unhashable type: '(\w+)'",
     lambda r: ("%s ne peut pas servir de clé de dictionnaire ni être mis dans un ensemble."
                % nom_type(r.group(1)).capitalize(),
                "Utilise un tuple ( ) à la place d'une liste.")),
]

REGLES_VALEUR = [
    (r"invalid literal for int\(\) with base \d+: (.*)",
     lambda r: ("Impossible de transformer le texte %s en nombre entier." % r.group(1),
                "Tu as validé sans rien écrire : il faut taper un nombre." if r.group(1) in ("''", '""') else
                "Pour un nombre à virgule, utilise float() et écris un point (3.5 et non 3,5)."
                if ("." in r.group(1) or "," in r.group(1)) else
                "Vérifie que c'est bien un nombre, sans lettres ni espaces.")),
    (r"could not convert string to float: (.*)",
     lambda r: ("Impossible de transformer le texte %s en nombre à virgule." % r.group(1),
                "Écris un point et non une virgule : 3.5 et non 3,5." if "," in r.group(1) else
                "Tu as validé sans rien écrire : il faut taper un nombre." if r.group(1) in ("''", '""') else
                "Vérifie que c'est bien un nombre, sans lettres ni espaces.")),
    (r"math domain error",
     lambda r: ("Calcul mathématique impossible.",
                "Par exemple : la racine carrée d'un nombre négatif, ou le logarithme de 0 "
                "ou d'un nombre négatif.")),
    (r"list\.remove\(x\): x not in list",
     lambda r: ("L'élément que tu veux retirer n'est pas dans la liste.",
                "Vérifie d'abord qu'il y est : if x in liste:")),
    (r"(.+) is not in list",
     lambda r: ("La valeur %s n'est pas dans la liste." % r.group(1),
                "Vérifie d'abord qu'elle y est : if x in liste:")),
    (r"substring not found",
     lambda r: ("Le morceau de texte cherché n'a pas été trouvé.",
                "Utilise plutôt find(), qui renvoie -1 au lieu de provoquer une erreur.")),
    (r"too many values to unpack \(expected (\d+)",
     lambda r: ("Il y a plus de valeurs que de variables pour les recevoir (%s variable(s))." % r.group(1),
                "Il faut autant de variables à gauche du = que de valeurs à droite.")),
    (r"not enough values to unpack \(expected (\d+), got (\d+)\)",
     lambda r: ("Il y a %s variable(s) mais seulement %s valeur(s)." % r.groups(),
                "Il faut autant de variables à gauche du = que de valeurs à droite.")),
    (r"empty range",
     lambda r: ("Le tirage au hasard est impossible : l'intervalle est vide.",
                "Dans randint(a, b), a doit être plus petit ou égal à b.")),
    (r"(max|min)\(\) (?:arg is an empty sequence|iterable argument is empty)",
     lambda r: ("Impossible de calculer %s() d'une liste vide." % r.group(1),
                "Vérifie que la liste contient des éléments avant d'appeler %s()." % r.group(1))),
]


def _par_regles(regles, exc, defaut):
    msg = str(exc)
    for motif, fabrique in regles:
        r = re.search(motif, msg)
        if r:
            return fabrique(r)
    return defaut(msg), _conseil_input([])


# --- Opérations entre un texte et un nombre ----------------------------------
# Python donne le même message pour « "Age : " + age » (on veut afficher) et pour
# « age + 10 » où age vient de input() (on veut calculer). On regarde donc la ligne
# et les vraies valeurs des variables pour donner le bon conseil.

SYMBOLES = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.Div: "/", ast.FloorDiv: "//",
            ast.Mod: "%", ast.Pow: "**"}
COMPARAISONS = {ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">="}
INCONNU = object()


def _valeur_simple(noeud, cadre):
    """Valeur d'une constante ou d'une variable (INCONNU pour le reste)."""
    if isinstance(noeud, ast.Constant):
        return noeud.value
    if isinstance(noeud, ast.Name) and cadre is not None:
        for espace in (cadre.f_locals, cadre.f_globals):
            if noeud.id in espace:
                return espace[noeud.id]
    return INCONNU


def _est_nombre_en_texte(valeur):
    try:
        float(str(valeur).strip().replace(",", "."))
        return True
    except ValueError:
        return False


def _ligne_input(nom, cadre):
    """Cherche la ligne « nom = input(...) » dans le fichier. Renvoie (numéro, correction) ou None."""
    if cadre is None:
        return None
    fichier = cadre.f_code.co_filename
    motif = re.compile(r"^(\s*)%s\s*=\s*(input\(.*\))\s*(#.*)?$" % re.escape(nom))
    for numero, ligne in enumerate(linecache.getlines(fichier), start=1):
        r = motif.match(ligne.rstrip("\n"))
        if r:
            return numero, "%s = int(%s)" % (nom, r.group(2))
    return None


def _operation_texte_nombre(cadre, code):
    """Analyse « texte + nombre » sur la ligne. Renvoie (explication, conseil) ou None."""
    try:
        arbre = ast.parse(code.strip())
    except SyntaxError:
        return None
    for noeud in ast.walk(arbre):
        if isinstance(noeud, ast.BinOp) and type(noeud.op) in SYMBOLES:
            gauche, droite, symbole = noeud.left, noeud.right, SYMBOLES[type(noeud.op)]
        elif isinstance(noeud, ast.Compare) and len(noeud.ops) == 1 and type(noeud.ops[0]) in COMPARAISONS:
            gauche, droite, symbole = noeud.left, noeud.comparators[0], COMPARAISONS[type(noeud.ops[0])]
        else:
            continue
        vg, vd = _valeur_simple(gauche, cadre), _valeur_simple(droite, cadre)
        for texte, v_texte, autre, v_autre in ((gauche, vg, droite, vd), (droite, vd, gauche, vg)):
            if not isinstance(v_texte, str):
                continue
            if v_autre is not INCONNU and not isinstance(v_autre, (int, float)):
                continue
            expression = ast.get_source_segment(code.strip(), noeud) or symbole

            # Cas 1 : une variable contient un nombre écrit en texte (souvent venu de input()).
            if isinstance(texte, ast.Name) and _est_nombre_en_texte(v_texte):
                nom = texte.id
                explication = ("La variable « %s » contient le texte %r et non un nombre : "
                               "Python ne peut pas calculer « %s »." % (nom, v_texte, expression))
                trouve = _ligne_input(nom, cadre)
                if trouve:
                    conseil = ("input() donne toujours du texte. Transforme-le en nombre dès la saisie, "
                               "ligne %d : %s" % trouve)
                else:
                    conseil = ("Transforme le texte en nombre avec int() (nombre entier) ou float() "
                               "(nombre à virgule) : int(%s)" % nom)
                return explication, conseil

            # Cas 2 : on veut coller un nombre dans un texte pour l'afficher.
            if symbole == "+":
                morceau = ast.get_source_segment(code.strip(), autre) or "valeur"
                explication = "On ne peut pas coller avec + un texte et un nombre."
                conseil = ("Pour mettre un nombre dans un texte, transforme-le en texte avec str() : "
                           "str(%s). Dans print(), tu peux aussi séparer les valeurs par des virgules."
                           % morceau)
                return explication, conseil
    return None


def _type(exc, cadre, dossier):
    msg = str(exc)
    if cadre is not None and ("concatenate str" in msg or "unsupported operand" in msg
                              or "not supported between" in msg):
        code = linecache.getline(cadre.f_code.co_filename, cadre.f_lineno)
        analyse = _operation_texte_nombre(cadre, code)
        if analyse:
            return analyse
    return _par_regles(REGLES_TYPE, exc,
                       lambda msg: "Une opération a été faite avec une valeur du mauvais type (%s)." % msg)


def _valeur(exc, cadre, dossier):
    expl, conseil = _par_regles(REGLES_VALEUR, exc,
                                lambda msg: "Une valeur n'est pas correcte pour cette opération : %s" % msg)
    if conseil == _conseil_input([]):
        conseil = None
    return expl, conseil


def _indice(exc, cadre, dossier):
    msg = str(exc)
    if "assignment index out of range" in msg:
        return ("On ne peut pas ajouter un élément en écrivant liste[i] = ... après la fin de la liste.",
                "Pour ajouter un élément à la fin d'une liste, utilise liste.append(valeur).")
    if "pop from empty" in msg:
        return ("Impossible de retirer un élément : la liste est vide.",
                "Vérifie que la liste n'est pas vide avant : if len(liste) > 0:")
    quoi = "lettre" if "string" in msg else "élément"
    return ("Tu demandes un %s qui n'existe pas : le numéro entre crochets (l'indice) est trop grand." % quoi,
            "Les indices commencent à 0 : une liste de 5 éléments va de l'indice 0 à l'indice 4. "
            "Utilise len() pour connaître la taille.")


def _cle(exc, cadre, dossier):
    cle = repr(exc.args[0]) if exc.args else "?"
    return ("La clé %s n'existe pas dans le dictionnaire." % cle,
            "Vérifie l'orthographe (majuscules comprises), ou teste d'abord : if cle in dico:")


def _division_zero(exc, cadre, dossier):
    return ("Division par zéro : c'est impossible, en Python comme en maths.",
            "Vérifie la valeur du diviseur avant de diviser, par exemple avec : if b != 0:")


def _recursion(exc, cadre, dossier):
    return ("Ta fonction s'appelle elle-même sans jamais s'arrêter (récursion infinie).",
            "Vérifie qu'il existe un cas de base où la fonction ne s'appelle plus, et que chaque "
            "appel s'en rapproche.")


def _fichier_introuvable(exc, cadre, dossier):
    return ("Le fichier « %s » est introuvable." % (exc.filename or "?"),
            "Le fichier doit être dans le même dossier que ton programme (%s). Vérifie aussi "
            "l'orthographe et l'extension (.txt, .csv...)." % dossier)


def _permission(exc, cadre, dossier):
    return ("Tu n'as pas le droit d'accéder au fichier « %s »." % (exc.filename or "?"),
            "Il est peut-être ouvert dans un autre logiciel, ou c'est un dossier et non un fichier.")


def _systeme(exc, cadre, dossier):
    return "Erreur liée à un fichier ou au système : %s" % exc, None


def _encodage(exc, cadre, dossier):
    return ("Impossible de lire ou d'écrire ce texte avec cet encodage.",
            "Pour lire un fichier, précise l'encodage : open(\"fichier.txt\", encoding=\"utf-8\")")


def _depassement(exc, cadre, dossier):
    return ("Le nombre est trop grand pour être calculé.",
            "Les nombres à virgule (float) ont une limite. Vérifie ta formule, ou utilise des nombres entiers.")


def _assertion(exc, cadre, dossier):
    detail = " Message : %s" % exc if str(exc) else ""
    return "Une vérification (assert) a échoué : la condition est fausse.%s" % detail, None


def _fin_saisie(exc, cadre, dossier):
    return "Le programme attendait une saisie (input) mais aucune n'est arrivée.", None


def _memoire(exc, cadre, dossier):
    return ("Le programme utilise trop de mémoire.",
            "Une boucle crée peut-être une liste qui grandit sans fin.")


EXPLICATIONS = [
    (UnboundLocalError, _locale_sans_valeur),
    (NameError, _nom_inconnu),
    (ModuleNotFoundError, _module_introuvable),
    (ImportError, _importation),
    (AttributeError, _attribut),
    (UnicodeError, _encodage),
    (TypeError, _type),
    (ValueError, _valeur),
    (IndexError, _indice),
    (KeyError, _cle),
    (ZeroDivisionError, _division_zero),
    (RecursionError, _recursion),
    (FileNotFoundError, _fichier_introuvable),
    (PermissionError, _permission),
    (OSError, _systeme),
    (OverflowError, _depassement),
    (AssertionError, _assertion),
    (EOFError, _fin_saisie),
    (MemoryError, _memoire),
]


# ---------------------------------------------------------------------------
# Fonction principale
# ---------------------------------------------------------------------------

def _categorie(exc):
    for classe, nom in CATEGORIES:
        if isinstance(exc, classe):
            return nom
    return "Erreur (%s)" % type(exc).__name__


def _cadre_eleve(exc, dossier):
    """Dernier endroit de la pile d'appels qui se trouve dans un fichier de l'élève."""
    choix = None
    tb = exc.__traceback__
    while tb is not None:
        fichier = tb.tb_frame.f_code.co_filename
        if not fichier.startswith("<") and os.path.dirname(os.path.abspath(fichier)) == dossier:
            choix = tb
        tb = tb.tb_next
    if choix is None:
        return None, None, None, None
    return choix.tb_frame, choix.tb_lineno, choix.tb_frame.f_code.co_filename, _colonnes(choix)


def _colonnes(tb):
    """Colonnes (début, fin), comptées depuis 0, de l'instruction qui a échoué sur sa ligne,
    ou None si Python ne les connaît pas (ou si l'instruction déborde sur plusieurs lignes)."""
    try:
        positions = list(tb.tb_frame.f_code.co_positions())
        debut_l, fin_l, debut, fin = positions[tb.tb_lasti // 2]
    except (AttributeError, IndexError, ValueError, TypeError):
        return None
    if debut_l != tb.tb_lineno or fin_l != debut_l or debut is None or fin is None or fin <= debut:
        return None
    return debut, fin


def expliquer(exc, fichier_principal):
    """Décrit une erreur en français.

    Renvoie un dictionnaire : type (nom Python de l'erreur, ex. SyntaxError),
    categorie, fichier, ligne, code, colonnes (début et fin de la partie fautive
    de la ligne, ou None), fonction, explication, conseil,
    original (le message Python d'origine).
    """
    fichier_principal = os.path.abspath(fichier_principal)
    dossier = os.path.dirname(fichier_principal)
    fonction = None
    colonnes = None

    if isinstance(exc, SyntaxError):
        fichier = os.path.abspath(exc.filename) if exc.filename else fichier_principal
        try:
            with open(fichier, encoding="utf-8") as f:
                lignes = f.read().split("\n")
        except OSError:
            lignes = []
        explication, conseil, ligne_corrigee = _expliquer_syntaxe(exc, lignes)
        ligne = ligne_corrigee or exc.lineno
        if ligne and 0 < ligne <= len(lignes):
            code = lignes[ligne - 1]
        else:
            code = exc.text or ""
        original = "%s: %s" % (type(exc).__name__, exc.msg)
        # Colonnes données par Python (comptées depuis 1), seulement si elles portent sur cette ligne.
        if ligne == exc.lineno and exc.offset:
            fin = getattr(exc, "end_offset", None)
            if not fin or getattr(exc, "end_lineno", ligne) != ligne or fin <= exc.offset:
                fin = exc.offset + 1
            colonnes = (exc.offset - 1, fin - 1)
    else:
        cadre, ligne, fichier, colonnes = _cadre_eleve(exc, dossier)
        code = linecache.getline(fichier, ligne) if fichier else ""
        if cadre is not None and cadre.f_code.co_name not in ("<module>",):
            fonction = cadre.f_code.co_name
        explication, conseil = "%s" % exc, None
        for classe, fabrique in EXPLICATIONS:
            if isinstance(exc, classe):
                explication, conseil = fabrique(exc, cadre, dossier)
                break
        original = "%s: %s" % (type(exc).__name__, exc) if str(exc) else type(exc).__name__

    code = (code or "").strip("\n").rstrip()
    if colonnes and not isinstance(exc, SyntaxError):
        # Dans la pile d'appels, Python compte les colonnes en octets (UTF-8) : on les ramène en caractères.
        octets = code.encode("utf-8")
        colonnes = tuple(len(octets[:c].decode("utf-8", "ignore")) for c in colonnes)
    if colonnes and colonnes[0] >= len(code):
        colonnes = None

    return {
        "type": type(exc).__name__,
        "categorie": _categorie(exc),
        "fichier": fichier,
        "ligne": ligne,
        "code": code,
        "colonnes": list(colonnes) if colonnes else None,
        "fonction": fonction,
        "explication": explication,
        "conseil": conseil,
        "original": original,
    }
