"""Clic droit : le menu standard du système (Couper, Copier, Coller, Tout sélectionner…).

pywebview supprime ce menu (sauf en mode débogage), car il contient aussi des
commandes de navigateur : Recharger, Inspecter l'élément, Retour… Ici, on le
remet avec seulement les commandes d'édition, pour que l'élève s'y retrouve.

Le menu n'apparaît que sur le code, la console et le champ de saisie : ailleurs,
l'interface l'empêche (voir l'écouteur « contextmenu » dans ui/app.js).

Tout est protégé : si une version de pywebview change, on garde son comportement
(pas de menu) plutôt que de planter.
"""

import os
import sys

JOURNAL = bool(os.environ.get("SQUAMATA_DEBUG_MENU"))  # affiche le contenu des menus


def activer():
    try:
        if sys.platform == "darwin":
            _macos()
        elif sys.platform == "win32":
            _windows()
        else:
            _linux()
    except Exception as exc:  # pragma: no cover - dépend du système
        if JOURNAL:
            print("clic droit indisponible :", exc)


# ----------------------------------------------------------------------
# macOS (WebKit)
# ----------------------------------------------------------------------
# Commandes WebKit gardées (numéros « tag » de WebKit) : Couper, Copier, Coller.
_MAC_COUPER, _MAC_COPIER, _MAC_COLLER = 13, 8, 14


def _macos():
    import AppKit
    import objc
    from webview.platforms import cocoa

    hote = cocoa.BrowserView.WebKitHost

    def willOpenMenu_withEvent_(self, menu, event):
        for item in list(menu.itemArray()):
            if JOURNAL:
                print("menu :", item.identifier(), "|", item.title(), "|", item.action(), "|", item.tag())
            garder = (item.action() == "forwardContextMenuAction:"
                      and item.tag() in (_MAC_COUPER, _MAC_COPIER, _MAC_COLLER))
            if not garder:
                menu.removeItem_(item)
        # WebKit ne propose pas « Tout sélectionner » : on l'ajoute (commande standard de macOS).
        menu.addItem_(AppKit.NSMenuItem.separatorItem())
        tout = AppKit.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
            "Tout sélectionner", "selectAll:", "")
        menu.addItem_(tout)
        _nettoyer_separateurs_mac(menu)

    hote.willOpenMenu_withEvent_ = objc.selector(
        willOpenMenu_withEvent_, selector=b"willOpenMenu:withEvent:", signature=b"v@:@@")


def _nettoyer_separateurs_mac(menu):
    """Pas de séparateur au début, à la fin ou deux à la suite."""
    precedent_separateur = True
    for item in list(menu.itemArray()):
        if item.isSeparatorItem():
            if precedent_separateur:
                menu.removeItem_(item)
            precedent_separateur = True
        else:
            precedent_separateur = False
    items = menu.itemArray()
    if len(items) and items[-1].isSeparatorItem():
        menu.removeItem_(items[-1])


# ----------------------------------------------------------------------
# Windows (WebView2)
# ----------------------------------------------------------------------
# Noms WebView2 des commandes gardées : les commandes d'édition.
_WIN_A_GARDER = {"undo", "redo", "cut", "copy", "paste", "selectAll"}


def _windows():
    from webview.platforms import edgechromium

    pret_original = edgechromium.EdgeChrome.on_webview_ready

    def on_webview_ready(self, sender, args):
        pret_original(self, sender, args)
        try:
            core = sender.CoreWebView2
            core.Settings.AreDefaultContextMenusEnabled = True
            core.ContextMenuRequested += _filtrer_menu_windows
        except Exception as exc:
            if JOURNAL:
                print("clic droit indisponible :", exc)

    edgechromium.EdgeChrome.on_webview_ready = on_webview_ready


def _filtrer_menu_windows(sender, args):
    try:
        elements = args.MenuItems
        for i in range(elements.Count - 1, -1, -1):
            nom = str(elements[i].Name)
            if JOURNAL:
                print("menu :", nom, "|", elements[i].Label)
            if nom not in _WIN_A_GARDER and str(elements[i].Kind) != "Separator":
                elements.RemoveAt(i)
        # Séparateurs en trop (début, fin, doublons).
        i = 0
        while i < elements.Count:
            sep = str(elements[i].Kind) == "Separator"
            if sep and (i == 0 or i == elements.Count - 1 or str(elements[i - 1].Kind) == "Separator"):
                elements.RemoveAt(i)
            else:
                i += 1
    except Exception as exc:
        if JOURNAL:
            print("menu non filtré :", exc)


# ----------------------------------------------------------------------
# Linux (WebKitGTK)
# ----------------------------------------------------------------------
def _linux():
    from webview.platforms import gtk

    init_original = gtk.BrowserView.__init__

    def __init__(self, window):
        init_original(self, window)
        try:
            _menu_linux(self.webview)
        except Exception as exc:
            if JOURNAL:
                print("clic droit indisponible :", exc)

    gtk.BrowserView.__init__ = __init__


def _menu_linux(vue):
    from gi.repository import GObject

    from webview.platforms.gtk import webkit

    # pywebview a branché un gestionnaire qui bloque tout menu : on le débranche.
    signal = GObject.signal_lookup("context-menu", type(vue))
    while True:
        ident = GObject.signal_handler_find(vue, GObject.SignalMatchType.ID, signal, 0, None, None, None)
        if not ident:
            break
        vue.disconnect(ident)

    A = webkit.ContextMenuAction
    garder = {A.CUT, A.COPY, A.PASTE, A.DELETE, A.SELECT_ALL}

    def menu(_vue, menu_contextuel, *_):
        for element in list(menu_contextuel.get_items()):
            if not element.is_separator() and element.get_stock_action() not in garder:
                menu_contextuel.remove(element)
        elements = menu_contextuel.get_items()
        # Séparateurs en trop.
        precedent = True
        for element in list(elements):
            if element.is_separator():
                if precedent:
                    menu_contextuel.remove(element)
                precedent = True
            else:
                precedent = False
        reste = menu_contextuel.get_items()
        if reste and reste[-1].is_separator():
            menu_contextuel.remove(reste[-1])
        return not menu_contextuel.get_n_items()  # True : pas de menu du tout

    vue.connect("context-menu", menu)
