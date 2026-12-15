"""Windows : la barre d'outils sert de barre de titre, comme sur Mac (bêta).

- La barre de titre de Windows est retirée (les bords restent : redimensionnement, ombre,
  coins arrondis, ancrage aux bords de l'écran).
- La page dessine sa propre barre de titre : la barre d'outils, avec l'icône à gauche et les
  boutons Réduire / Agrandir / Fermer à droite.
- Les parties vides de cette barre sont marquées en CSS « app-region: drag » : avec le réglage
  IsNonClientRegionSupportEnabled de WebView2, Windows les traite comme une vraie barre de titre
  (déplacement, double-clic pour agrandir, ancrage, menu système).
"""

import sys
import threading

WM_NCCALCSIZE = 0x0083
SM_CYFRAME = 33
SM_CXPADDEDBORDER = 92
SWP_CHANGEMENT_DE_CADRE = 0x0020 | 0x0002 | 0x0001 | 0x0004 | 0x0010  # FRAMECHANGED|NOMOVE|NOSIZE|NOZORDER|NOACTIVATE

_garder = []  # rappels ctypes : doivent rester en vie tant que la fenêtre existe


def activer(fenetre, api):
    if sys.platform != "win32":
        return False
    try:
        from webview.platforms import edgechromium
    except Exception:  # autre moteur que WebView2 : barre de titre normale
        return False

    # 1. WebView2 : les zones « app-region: drag » deviennent la barre de titre.
    ancien = edgechromium.EdgeChrome.on_webview_ready

    def on_webview_ready(self, sender, args):
        if args.IsSuccess:
            try:
                sender.CoreWebView2.Settings.IsNonClientRegionSupportEnabled = True
            except Exception as e:  # WebView2 trop ancien : la fenêtre ne pourra pas être déplacée
                print("Squamata : barre de titre intégrée indisponible :", e, file=sys.stderr)
        ancien(self, sender, args)

    edgechromium.EdgeChrome.on_webview_ready = on_webview_ready

    # 2. Retrait de la barre de titre de Windows, une fois la fenêtre créée.
    def retirer():
        try:
            from System import Action

            formulaire = fenetre.native
            formulaire.Invoke(Action(lambda: _retirer_barre_titre(formulaire.Handle.ToInt64())))
        except Exception as e:
            print("Squamata : barre de titre Windows conservée :", e, file=sys.stderr)

    fenetre.events.shown += retirer

    # 3. Bouton Agrandir / Restaurer : son icône suit l'état de la fenêtre (y compris après un
    #    double-clic sur la barre ou un ancrage).
    def agrandie(oui):
        api._fenetre_agrandie = oui
        js = f"document.body.classList.toggle('fenetre-agrandie', {'true' if oui else 'false'})"
        threading.Thread(target=fenetre.run_js, args=(js,), daemon=True).start()

    fenetre.events.maximized += lambda: agrandie(True)
    fenetre.events.restored += lambda: agrandie(False)
    return True


def _retirer_barre_titre(hwnd):
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    comctl32 = ctypes.windll.comctl32
    LRESULT = ctypes.c_ssize_t
    PROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM,
                              ctypes.c_size_t, ctypes.c_size_t)
    comctl32.SetWindowSubclass.argtypes = [wintypes.HWND, PROC, ctypes.c_size_t, ctypes.c_size_t]
    comctl32.DefSubclassProc.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    comctl32.DefSubclassProc.restype = LRESULT
    user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND] + [ctypes.c_int] * 4 + [wintypes.UINT]

    class NCCALCSIZE_PARAMS(ctypes.Structure):
        _fields_ = [("rgrc", wintypes.RECT * 3), ("lppos", ctypes.c_void_p)]

    def proc(h, msg, wparam, lparam, _id, _donnees):
        if msg == WM_NCCALCSIZE and wparam:
            params = ctypes.cast(lparam, ctypes.POINTER(NCCALCSIZE_PARAMS)).contents
            haut = params.rgrc[0].top
            # Windows calcule les bords (gauche, droite, bas) ; on rend la barre de titre à la page.
            comctl32.DefSubclassProc(h, msg, wparam, lparam)
            params.rgrc[0].top = haut
            if user32.IsZoomed(h):
                # Fenêtre agrandie : Windows la fait déborder de l'écran de l'épaisseur du bord.
                dpi = user32.GetDpiForWindow(h)
                params.rgrc[0].top += (user32.GetSystemMetricsForDpi(SM_CYFRAME, dpi)
                                       + user32.GetSystemMetricsForDpi(SM_CXPADDEDBORDER, dpi))
            return 0
        return comctl32.DefSubclassProc(h, msg, wparam, lparam)

    rappel = PROC(proc)
    _garder.append(rappel)
    comctl32.SetWindowSubclass(hwnd, rappel, 1, 0)
    user32.SetWindowPos(hwnd, None, 0, 0, 0, 0, SWP_CHANGEMENT_DE_CADRE)
