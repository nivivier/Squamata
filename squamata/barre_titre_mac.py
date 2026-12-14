"""macOS : barre d'outils fusionnée avec la barre de titre (essai).

La page occupe toute la fenêtre, barre de titre comprise (rendue transparente). Les trois
boutons rouge, orange et vert sont replacés au milieu de la barre d'outils de la page, et un
clic dans une partie vide de cette barre déplace la fenêtre (double-clic : agrandir), comme
dans les applications Apple.
"""

import threading

HAUTEUR_BARRE = 52   # px : hauteur de la barre d'outils (--hauteur-barre dans style.css)

_zones = []          # boutons de la barre d'outils : (x, y, largeur, hauteur), depuis le haut-gauche
_observateurs = []   # gardés en vie tant que la fenêtre existe


def definir_zones(zones):
    """Appelée par la page : là où un clic doit aller à un bouton, pas déplacer la fenêtre."""
    global _zones
    _zones = [tuple(float(v) for v in z) for z in zones]


def activer(fenetre):
    try:
        import AppKit
        import objc
        from PyObjCTools import AppHelper
        from webview.platforms import cocoa
    except Exception:  # autre système ou pywebview modifié : barre de titre normale
        return False

    hote = cocoa.BrowserView.WebKitHost
    ancien = hote.mouseDown_

    def mouseDown_(self, event):
        w = self.window()
        if w is not None and not (w.styleMask() & AppKit.NSWindowStyleMaskFullScreen):
            p = self.convertPoint_fromView_(event.locationInWindow(), None)
            x = p.x
            y = p.y if self.isFlipped() else self.frame().size.height - p.y
            dans_un_bouton = any(zx <= x <= zx + zl and zy <= y <= zy + zh for zx, zy, zl, zh in _zones)
            if y < HAUTEUR_BARRE and not dans_un_bouton:
                if event.clickCount() == 2:
                    _double_clic(AppKit, w)
                else:
                    w.performWindowDragWithEvent_(event)
                return
        ancien(self, event)

    hote.mouseDown_ = objc.selector(mouseDown_, selector=b"mouseDown:", signature=b"v@:@")

    def preparer():
        w = fenetre.native
        w.setStyleMask_(w.styleMask() | AppKit.NSWindowStyleMaskFullSizeContentView)
        w.setTitlebarAppearsTransparent_(True)
        w.setTitleVisibility_(AppKit.NSWindowTitleHidden)
        # pywebview peint le fond de la barre de titre : on l'enlève pour voir la page dessous.
        try:
            w.contentView().superview().subviews().lastObject().setBackgroundColor_(AppKit.NSColor.clearColor())
        except Exception:
            pass
        # Une barre d'outils système vide, style « unifié » : la barre de titre prend la hauteur de
        # notre barre d'outils (52 px) et macOS y centre lui-même les trois boutons.
        barre = AppKit.NSToolbar.alloc().initWithIdentifier_("squamata")
        barre.setShowsBaselineSeparator_(False)
        w.setToolbar_(barre)
        w.setToolbarStyle_(AppKit.NSWindowToolbarStyleUnified)

        centre = AppKit.NSNotificationCenter.defaultCenter()

        def plein_ecran(actif):
            # Hors du fil principal : run_js attend la page.
            js = f"document.body.classList.toggle('plein-ecran-mac', {'true' if actif else 'false'})"
            threading.Thread(target=fenetre.run_js, args=(js,), daemon=True).start()

        for nom, rappel in (
            (AppKit.NSWindowWillEnterFullScreenNotification, lambda n: plein_ecran(True)),
            (AppKit.NSWindowWillExitFullScreenNotification, lambda n: plein_ecran(False)),
            # En plein écran, macOS garderait la barre d'outils système par-dessus le haut de la page.
            # On la cache avant d'y entrer et on ne la remet qu'une fois sorti : remise plus tôt, la
            # barre de titre garderait sa hauteur normale (boutons rouge, orange, vert trop hauts).
            (AppKit.NSWindowWillEnterFullScreenNotification, lambda n: barre.setVisible_(False)),
            (AppKit.NSWindowDidExitFullScreenNotification, lambda n: barre.setVisible_(True)),
        ):
            _observateurs.append(centre.addObserverForName_object_queue_usingBlock_(nom, w, None, rappel))

    def preparer_sans_planter():
        try:
            preparer()
        except Exception:  # essai : on garde la fenêtre normale plutôt que de planter
            import traceback
            traceback.print_exc()

    fenetre.events.shown += lambda: AppHelper.callAfter(preparer_sans_planter)
    return True


def _double_clic(AppKit, w):
    """Double-clic dans la barre : comme le réglage du Mac (agrandir, réduire ou rien)."""
    action = AppKit.NSUserDefaults.standardUserDefaults().stringForKey_("AppleActionOnDoubleClick")
    if action == "Minimize":
        w.performMiniaturize_(None)
    elif action != "None":
        w.performZoom_(None)
