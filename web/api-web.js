/* Squamata (version web) — remplace la partie Python de l'application.
 *
 * L'interface (ui/app.js) est la même que dans l'application : elle appelle
 * `pywebview.api.nom_methode(...)`. Ici, ces méthodes sont écrites en JavaScript :
 *   - fichiers : fenêtres Ouvrir / Enregistrer du navigateur (ou import / téléchargement) ;
 *   - exécution : Python (Pyodide) dans un worker, voir worker.js ;
 *   - réglages et brouillon : stockés dans le navigateur (localStorage).
 */
"use strict";

(function () {
  const INFOS_URL = "infos-python.json";
  const DOSSIER_ELEVE = "/home/pyodide/eleve/";
  const DEFAUTS = { taille_police: 14, position_console: "bas", proportion_console: 0.35, theme: "auto" };
  const CLE_REGLAGES = "squamata.reglages";
  const CLE_BROUILLON = "squamata.brouillon";
  const DELAI_ARRET_FORCE = 1500; // ms avant de couper le worker si Python ne s'arrête pas

  const partageOk = typeof SharedArrayBuffer !== "undefined" && self.crossOriginIsolated;
  let reglages = lireReglages();
  let nom = "sans titre";
  let poignee = null;          // fichier ouvert (Chrome, Edge) : on peut y réenregistrer
  let modifie = false;

  /* ---------------- Isolation (indispensable pour input() et Arrêter) ---------------- */
  // Le navigateur n'accepte la mémoire partagée que si la page est « isolée ».
  // Le fichier .htaccess s'en charge ; sinon, un service worker (sw.js) le fait.
  async function isoler() {
    if (partageOk || !window.isSecureContext || !("serviceWorker" in navigator)) return true;
    try {
      await navigator.serviceWorker.register("sw.js");
      await navigator.serviceWorker.ready; // actif : il s'appliquera après le rechargement
      if (!navigator.serviceWorker.controller && !sessionStorage.getItem("squamata.recharge")) {
        sessionStorage.setItem("squamata.recharge", "1");
        location.reload();
        return false;
      }
    } catch (e) {
      console.warn("Service worker indisponible :", e);
    }
    return true;
  }

  /* ---------------- Exécution ---------------- */
  let erreurChargement = null; // message si Python n'a pas pu démarrer
  let worker = null, pret = false, enAttente = null, enCours = false, arrete = false, minuteurArret = null;
  let partage = null, controle = null, donnees = null, interruption = null;
  const encodeur = new TextEncoder();

  function creerWorker() {
    pret = false;
    erreurChargement = null;
    if (partageOk && !partage) {
      partage = {
        controle: new SharedArrayBuffer(16),
        donnees: new SharedArrayBuffer(256 * 1024),
        interruption: new SharedArrayBuffer(1),
      };
      controle = new Int32Array(partage.controle);
      donnees = new Uint8Array(partage.donnees);
      interruption = new Uint8Array(partage.interruption);
    }
    worker = new Worker("worker.js", { type: "module" });
    worker.onmessage = (e) => recevoirDuWorker(e.data);
    worker.onerror = (e) => echec(e.message || "un fichier du site n'a pas pu être chargé");
    worker.postMessage({ type: "init", partage });
  }

  function envoyerALInterface(evenements) {
    window.squamata.recevoir(evenements);
  }

  function texteEtat(texte) {
    const etat = document.getElementById("etat");
    if (etat && !etat.hidden) etat.textContent = texte;
  }

  function finir(code) {
    clearTimeout(minuteurArret);
    if (!enCours) return;
    enCours = false;
    envoyerALInterface([["fin", { code, arrete }]]);
  }

  function messageEchec() {
    return "Python n'a pas pu démarrer dans le navigateur : " + erreurChargement + ".\n"
      + "Recharge la page. Si le problème continue, le site est peut-être mal installé "
      + "(voir « Version web » dans le README de Squamata).\n";
  }

  // Une erreur au chargement arrive souvent avant le premier clic sur Exécuter :
  // on la garde pour l'afficher à ce moment-là au lieu d'attendre indéfiniment.
  function echec(message) {
    console.error("Squamata :", message);
    if (!pret) erreurChargement = message;
    if (enCours) {
      enAttente = null;
      envoyerALInterface([["texte", pret ? "Erreur interne : " + message + "\n" : messageEchec()]]);
      finir(1);
    }
  }

  function recevoirDuWorker(m) {
    if (m.type === "pret") {
      pret = true;
      if (enAttente) { const a = enAttente; enAttente = null; texteEtat("En cours"); lancer(a); }
    } else if (m.type === "texte") {
      if (enCours && !arrete) envoyerALInterface([["texte", m.texte]]);
      if (controle) { Atomics.sub(controle, 2, 1); Atomics.notify(controle, 2); }
    } else if (m.type === "erreur") {
      if (!enCours || arrete) return;
      const info = m.info;
      info.fichierCourant = info.fichier === DOSSIER_ELEVE + nomPourPython();
      if (!info.fichierCourant && info.fichier) info.nomFichier = info.fichier.split("/").pop();
      envoyerALInterface([["erreur", info]]);
    } else if (m.type === "sansSaisie") {
      envoyerALInterface([["texte",
        "\n[input() ne peut pas fonctionner ici : le site n'est pas réglé pour (fichier .htaccess de Squamata) "
        + "ou le navigateur est trop ancien. Le programme s'arrête.]\n"]]);
    } else if (m.type === "fin") {
      finir(m.code);
    } else if (m.type === "echec") {
      echec(m.message);
    }
  }

  function nomPourPython() {
    return /\.py$/i.test(nom) ? nom : "sans_titre.py";
  }

  function lancer(source) {
    if (controle) {
      Atomics.store(controle, 0, 0);
      Atomics.store(controle, 2, 0);
      interruption[0] = 0;
    }
    worker.postMessage({ type: "executer", source, nom: nomPourPython() });
  }

  /* ---------------- Fichiers ---------------- */
  function nettoyer(texte) {
    return texte.replace(/^﻿/, "").replace(/\r\n?/g, "\n").replace(/\t/g, "    ");
  }

  function avecExtension(n) {
    return /\.py$/i.test(n) ? n : n + ".py";
  }

  const TYPES = [{ description: "Programmes Python", accept: { "text/x-python": [".py"] } }];
  const annule = (e) => e && e.name === "AbortError";

  function choisirFichierClassique() {
    return new Promise((resoudre) => {
      const champ = document.createElement("input");
      champ.type = "file";
      champ.accept = ".py,text/x-python,text/plain";
      champ.onchange = () => resoudre(champ.files[0] || null);
      champ.addEventListener("cancel", () => resoudre(null));
      champ.click();
    });
  }

  function telecharger(nomFichier, contenu) {
    const lien = document.createElement("a");
    lien.href = URL.createObjectURL(new Blob([contenu], { type: "text/x-python;charset=utf-8" }));
    lien.download = nomFichier;
    document.body.appendChild(lien);
    lien.click();
    lien.remove();
    setTimeout(() => URL.revokeObjectURL(lien.href), 10000);
  }

  async function ecrireDans(p, contenu) {
    const flux = await p.createWritable();
    await flux.write(contenu);
    await flux.close();
  }

  /* ---------------- Réglages et brouillon ---------------- */
  function lireReglages() {
    try {
      const r = Object.assign({}, DEFAUTS, JSON.parse(localStorage.getItem(CLE_REGLAGES) || "{}"));
      r.taille_police = Math.max(8, Math.min(40, Math.round(+r.taille_police || 14)));
      if (!["bas", "droite"].includes(r.position_console)) r.position_console = DEFAUTS.position_console;
      if (!["auto", "clair", "sombre", "fantaisie"].includes(r.theme)) r.theme = DEFAUTS.theme;
      r.proportion_console = Math.max(0.15, Math.min(0.85, +r.proportion_console || 0.35));
      return r;
    } catch (e) {
      return Object.assign({}, DEFAUTS);
    }
  }

  // Le travail en cours est gardé dans le navigateur : un rechargement de page ne le perd pas.
  function sauverBrouillon() {
    const lire = window.squamata && window.squamata.contenu;
    if (!lire) return;
    const contenu = lire();
    try {
      if (!contenu && nom === "sans titre") localStorage.removeItem(CLE_BROUILLON);
      else localStorage.setItem(CLE_BROUILLON, JSON.stringify({ nom, contenu, modifie }));
    } catch (e) { /* stockage plein ou interdit : tant pis */ }
  }

  function lireBrouillon() {
    try {
      const b = JSON.parse(localStorage.getItem(CLE_BROUILLON) || "null");
      return b && typeof b.contenu === "string" ? b : null;
    } catch (e) {
      return null;
    }
  }

  function plateforme() {
    const p = (navigator.userAgentData && navigator.userAgentData.platform) || navigator.platform || "";
    if (/mac|iphone|ipad/i.test(p)) return "mac";
    if (/win/i.test(p)) return "windows";
    return "linux";
  }

  /* ---------------- L'API vue par l'interface ---------------- */
  const api = {
    async demarrer() {
      if (!(await isoler())) return new Promise(() => {}); // la page se recharge
      const infos = await (await fetch(INFOS_URL)).json();
      creerWorker();
      setInterval(sauverBrouillon, 3000);
      addEventListener("pagehide", sauverBrouillon);
      addEventListener("beforeunload", sauverBrouillon);
      const brouillon = lireBrouillon();
      if (brouillon) nom = brouillon.nom || "sans titre";
      return Object.assign(infos, {
        reglages,
        plateforme: plateforme(),
        fichier: brouillon ? { nom, contenu: brouillon.contenu, aUnFichier: false } : null,
      });
    },

    signaler_modification(m) {
      modifie = !!m;
      document.title = nom + (modifie ? " (modifié)" : "") + " — Squamata";
    },

    nouveau() {
      nom = "sans titre";
      poignee = null;
      modifie = false;
      localStorage.removeItem(CLE_BROUILLON);
      document.title = "Squamata";
      return { nom };
    },

    async ouvrir() {
      let fichier = null;
      try {
        if (window.showOpenFilePicker) {
          const [p] = await showOpenFilePicker({ types: TYPES, multiple: false });
          poignee = p;
          fichier = await p.getFile();
        } else {
          fichier = await choisirFichierClassique();
          poignee = null;
        }
      } catch (e) {
        if (annule(e)) return null;
        return { erreur: "Impossible d'ouvrir le fichier : " + e.message };
      }
      if (!fichier) return null;
      nom = fichier.name;
      modifie = false;
      return { nom, contenu: nettoyer(await fichier.text()) };
    },

    async enregistrer(contenu) {
      if (!poignee) return api.enregistrer_sous(contenu);
      try {
        await ecrireDans(poignee, contenu);
      } catch (e) {
        return { erreur: "Impossible d'enregistrer « " + nom + " » : " + e.message };
      }
      modifie = false;
      sauverBrouillon();
      return { nom };
    },

    async enregistrer_sous(contenu) {
      const propose = nom === "sans titre" ? "mon_programme.py" : avecExtension(nom);
      if (window.showSaveFilePicker) {
        try {
          const p = await showSaveFilePicker({ suggestedName: propose, types: TYPES });
          await ecrireDans(p, contenu);
          poignee = p;
          nom = p.name;
        } catch (e) {
          if (annule(e)) return null;
          return { erreur: "Impossible d'enregistrer : " + e.message };
        }
      } else {
        // Firefox, Safari : le fichier va dans le dossier Téléchargements.
        nom = propose;
        telecharger(nom, contenu);
      }
      modifie = false;
      sauverBrouillon();
      return { nom };
    },

    executer(contenu) {
      enCours = true;
      arrete = false;
      if (pret) lancer(contenu);
      else if (erreurChargement) {
        setTimeout(() => { envoyerALInterface([["texte", messageEchec()]]); finir(1); }, 0);
      } else {
        enAttente = contenu;
        setTimeout(() => { if (enAttente !== null) texteEtat("Chargement de Python…"); }, 0);
      }
      sauverBrouillon();
      return { nom, enregistre: false };
    },

    envoyer(ligne) {
      if (!controle) return;
      const octets = encodeur.encode(String(ligne)).slice(0, donnees.length);
      donnees.set(octets);
      Atomics.store(controle, 1, octets.length);
      Atomics.store(controle, 0, 1);
      Atomics.notify(controle, 0);
    },

    arreter() {
      if (!enCours) return;
      arrete = true;
      if (enAttente !== null) { enAttente = null; finir(-9); return; }
      if (controle) {
        interruption[0] = 2;                     // Python lève KeyboardInterrupt
        Atomics.store(controle, 0, 2);           // réveille un input() en attente
        Atomics.notify(controle, 0);
        Atomics.store(controle, 2, 0);           // débloque un print() en attente
        Atomics.notify(controle, 2);
      }
      // Si Python ne répond pas (calcul dans du code non Python), on coupe le worker.
      minuteurArret = setTimeout(() => {
        if (!enCours) return;
        worker.terminate();
        creerWorker();
        finir(-9);
      }, controle ? DELAI_ARRET_FORCE : 0);
    },

    changer_reglages(changements) {
      Object.assign(reglages, changements || {});
      localStorage.setItem(CLE_REGLAGES, JSON.stringify(reglages));
      reglages = lireReglages();
      return reglages;
    },

    quitter() {},
  };

  window.pywebview = { api };
})();
