/* Squamata — logique de l'interface.
 *
 * Communication avec Python :
 *   - JS → Python : await api.nom_methode(...)  (voir squamata/interface.py, classe Api)
 *   - Python → JS : window.squamata.recevoir(...), window.squamata.demanderFermeture()
 */
"use strict";

const {
  EditorState, EditorView, Compartment, StateEffect, StateField, Decoration, keymap, lineNumbers,
  highlightActiveLine, highlightActiveLineGutter, drawSelection, highlightSpecialChars, placeholder,
  history, defaultKeymap, historyKeymap, indentWithTab, indentOnInput, bracketMatching, indentUnit,
  syntaxHighlighting, HighlightStyle, syntaxTree, autocompletion, completionKeymap, closeBrackets,
  closeBracketsKeymap, searchKeymap, highlightSelectionMatches, setDiagnostics, lintGutter, python, tags: t,
} = CM;

let api = null;          // pont vers Python (pywebview.api)
let infos = null;        // informations données par Python au démarrage
let reglages = {};
let vue = null;          // l'éditeur CodeMirror
let docEnregistre = null;
let enCours = false;
let saisie = null;       // champ de saisie pour input()
let dialogueOuvert = null;

const $ = (sel, racine = document) => racine.querySelector(sel);
const MAC = () => infos && infos.plateforme === "mac";

/* ------------------------------------------------------------------ *
 * Icônes (dessins inspirés de Lucide, licence ISC)                   *
 * ------------------------------------------------------------------ */
const ICONES = {
  nouveau: '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/><path d="M14 2v4a2 2 0 0 0 2 2h4"/><path d="M9 15h6"/><path d="M12 18v-6"/>',
  ouvrir: '<path d="m6 14 1.5-2.9A2 2 0 0 1 9.24 10H20a2 2 0 0 1 1.94 2.5l-1.54 6a2 2 0 0 1-1.95 1.5H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h3.9a2 2 0 0 1 1.69.9l.81 1.2a2 2 0 0 0 1.67.9H18a2 2 0 0 1 2 2v2"/>',
  enregistrer: '<path d="M15.2 3a2 2 0 0 1 1.4.6l3.8 3.8a2 2 0 0 1 .6 1.4V19a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z"/><path d="M17 21v-7a1 1 0 0 0-1-1H8a1 1 0 0 0-1 1v7"/><path d="M7 3v4a1 1 0 0 0 1 1h7"/>',
  executer: { plein: true, d: '<path d="M7 4.5v15a1 1 0 0 0 1.5.86l12.5-7.5a1 1 0 0 0 0-1.72L8.5 3.64A1 1 0 0 0 7 4.5Z"/>' },
  arreter: { plein: true, d: '<rect x="5" y="5" width="14" height="14" rx="2.5"/>' },
  effacer: '<path d="M3 6h18"/><path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"/><path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/>',
  alerte: '<circle cx="12" cy="12" r="10"/><path d="M12 8v4"/><path d="M12 16h.01"/>',
  conseil: '<path d="M15 14c.2-1 .7-1.7 1.5-2.5 1-.9 1.5-2.2 1.5-3.5A6 6 0 0 0 6 8c0 1 .2 2.2 1.5 3.5.7.7 1.3 1.5 1.5 2.5"/><path d="M9 18h6"/><path d="M10 22h4"/>',
  ok: '<circle cx="12" cy="12" r="10"/><path d="m9 12 2 2 4-4"/>',
  plus: '<path d="M5 12h14"/><path d="M12 5v14"/>',
  moins: '<path d="M5 12h14"/>',
  "console-bas": '<rect width="18" height="18" x="3" y="3" rx="2"/><path d="M3 15h18"/>',
  "console-droite": '<rect width="18" height="18" x="3" y="3" rx="2"/><path d="M15 3v18"/>',
  auto: '<rect width="20" height="14" x="2" y="3" rx="2"/><path d="M8 21h8"/><path d="M12 17v4"/>',
  clair: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2"/><path d="M12 20v2"/><path d="m4.93 4.93 1.41 1.41"/><path d="m17.66 17.66 1.41 1.41"/><path d="M2 12h2"/><path d="M20 12h2"/><path d="m6.34 17.66-1.41 1.41"/><path d="m19.07 4.93-1.41 1.41"/>',
  sombre: '<path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/>',
  fantaisie: '<circle cx="12" cy="12" r="3"/><path d="M12 16.5A4.5 4.5 0 1 1 7.5 12 4.5 4.5 0 1 1 12 7.5a4.5 4.5 0 1 1 4.5 4.5 4.5 4.5 0 1 1-4.5 4.5"/>',
};

function icone(nom) {
  const def = ICONES[nom];
  if (!def) return "";
  const plein = typeof def === "object" && def.plein;
  const d = typeof def === "object" ? def.d : def;
  return `<svg class="icone${plein ? " plein" : ""}" viewBox="0 0 24 24" aria-hidden="true">${d}</svg>`;
}

function placerIcones(racine = document) {
  racine.querySelectorAll("[data-icone]").forEach((el) => {
    if (!el.querySelector("svg")) el.insertAdjacentHTML("afterbegin", icone(el.dataset.icone));
  });
}

/* ------------------------------------------------------------------ *
 * Info-bulles                                                         *
 * ------------------------------------------------------------------ */
const bulle = document.createElement("div");
bulle.className = "info-bulle";
let minuteurBulle = null;

function texteRaccourci(r) {
  if (!r) return "";
  if (r.startsWith("F")) return r;
  return MAC() ? "⌘" + r : "Ctrl+" + r;
}

let bulleBloquee = null;
document.addEventListener("mouseover", (e) => {
  const cible = e.target.closest("[data-aide]");
  clearTimeout(minuteurBulle);
  if (cible !== bulleBloquee) bulleBloquee = null;
  if (!cible || bulleBloquee) { bulle.classList.remove("visible"); return; }
  minuteurBulle = setTimeout(() => {
    const r = cible.dataset.raccourci;
    bulle.innerHTML = cible.dataset.aide + (r ? `<kbd>${texteRaccourci(r)}</kbd>` : "");
    document.body.appendChild(bulle);
    const b = cible.getBoundingClientRect();
    const l = bulle.getBoundingClientRect();
    let x = b.left + b.width / 2 - l.width / 2;
    x = Math.max(8, Math.min(window.innerWidth - l.width - 8, x));
    bulle.style.left = x + "px";
    // Sous l'élément, ou au-dessus s'il n'y a pas la place (barre d'état en bas).
    const dessous = b.bottom + 8 + l.height <= window.innerHeight - 4;
    bulle.style.top = (dessous ? b.bottom + 8 : b.top - 8 - l.height) + "px";
    bulle.classList.add("visible");
  }, 450);
});
document.addEventListener("mousedown", (e) => {
  clearTimeout(minuteurBulle);
  bulle.classList.remove("visible");
  bulleBloquee = e.target.closest("[data-aide]");  // pas de bulle juste après un clic
});

/* ------------------------------------------------------------------ *
 * Notifications                                                       *
 * ------------------------------------------------------------------ */
function notifier(texte, genre = "info") {
  const n = document.createElement("div");
  n.className = "notification " + genre;
  n.innerHTML = icone(genre === "erreur" ? "alerte" : "ok") + "<span></span>";
  n.querySelector("span").textContent = texte;
  $("#notifications").appendChild(n);
  setTimeout(() => {
    n.classList.add("sortie");
    setTimeout(() => n.remove(), 300);
  }, genre === "erreur" ? 5000 : 1800);
}

/* ------------------------------------------------------------------ *
 * Dialogues                                                           *
 * ------------------------------------------------------------------ */
function ouvrirDialogue(element) {
  fermerDialogue();
  const voile = $("#voile");
  voile.innerHTML = "";
  voile.appendChild(element);
  voile.hidden = false;
  dialogueOuvert = element;
  placerIcones(element);
  const bouton = element.querySelector(".principal") || element.querySelector("button");
  if (bouton) bouton.focus();
}

function fermerDialogue() {
  const voile = $("#voile");
  if (dialogueOuvert && dialogueOuvert.quandFerme) dialogueOuvert.quandFerme();
  voile.hidden = true;
  voile.innerHTML = "";
  dialogueOuvert = null;
  if (vue) vue.focus();
}

/** Pose une question. boutons : [{cle, texte, style}]. Renvoie la clé choisie (null si annulé). */
function demander(titre, message, boutons) {
  return new Promise((resoudre) => {
    const d = document.createElement("div");
    d.className = "dialogue question";
    d.setAttribute("role", "alertdialog");
    d.innerHTML = `<h2></h2><p></p><div class="pied-dialogue"><span class="espace"></span></div>`;
    $("h2", d).textContent = titre;
    $("p", d).textContent = message;
    const pied = $(".pied-dialogue", d);
    let choisi = null;
    for (const b of boutons) {
      const bouton = document.createElement("button");
      bouton.className = "bouton " + (b.style || "");
      bouton.textContent = b.texte;
      bouton.onclick = () => { choisi = b.cle; fermerDialogue(); };
      if (b.cle === null) pied.insertBefore(bouton, pied.firstChild);
      else pied.appendChild(bouton);
    }
    d.quandFerme = () => resoudre(choisi);
    ouvrirDialogue(d);
  });
}

/* ------------------------------------------------------------------ *
 * Éditeur                                                             *
 * ------------------------------------------------------------------ */
const styleSyntaxe = HighlightStyle.define([
  { tag: [t.keyword, t.controlKeyword, t.definitionKeyword, t.operatorKeyword, t.moduleKeyword], color: "var(--syn-motcle)" },
  { tag: [t.string, t.special(t.string), t.docString], color: "var(--syn-texte)" },
  { tag: [t.number, t.bool, t.null], color: "var(--syn-nombre)" },
  { tag: t.comment, color: "var(--syn-commentaire)", fontStyle: "italic" },
  { tag: [t.function(t.variableName), t.function(t.propertyName)], color: "var(--syn-fonction)" },
  { tag: [t.definition(t.variableName), t.function(t.definition(t.variableName))], color: "var(--syn-definition)", fontWeight: "600" },
  { tag: [t.className, t.definition(t.className)], color: "var(--syn-classe)" },
  { tag: t.self, color: "var(--syn-self)", fontStyle: "italic" },
  { tag: t.propertyName, color: "var(--syn-propriete)" },
  { tag: [t.operator, t.compareOperator, t.arithmeticOperator, t.logicOperator, t.updateOperator], color: "var(--syn-operateur)" },
  { tag: t.escape, color: "var(--syn-nombre)" },
  { tag: t.invalid, color: "var(--danger)" },
]);

const themeEditeur = EditorView.theme({
  "&": { backgroundColor: "var(--code-fond)", color: "var(--texte)", height: "100%" },
  "&.cm-focused": { outline: "none" },
  ".cm-scroller": { fontFamily: "var(--police-code)", lineHeight: "1.6", overflow: "auto" },
  ".cm-content": { padding: "10px 0 40vh", caretColor: "var(--code-curseur)" },
  ".cm-line": { padding: "0 16px 0 6px" },
  ".cm-cursor, .cm-dropCursor": { borderLeftColor: "var(--code-curseur)", borderLeftWidth: "2px" },
  "&.cm-focused > .cm-scroller > .cm-selectionLayer .cm-selectionBackground, .cm-selectionBackground, ::selection":
    { backgroundColor: "var(--code-selection) !important" },
  ".cm-activeLine": { backgroundColor: "var(--code-ligne-active)" },
  ".cm-gutters": { backgroundColor: "var(--code-fond)", color: "var(--code-gouttiere)", border: "none", paddingLeft: "8px" },
  ".cm-lineNumbers .cm-gutterElement": { padding: "0 10px 0 6px", minWidth: "32px" },
  ".cm-activeLineGutter": { backgroundColor: "transparent", color: "var(--texte)" },
  ".cm-matchingBracket": { backgroundColor: "var(--accent-doux)", outline: "1px solid var(--accent)", borderRadius: "2px" },
  ".cm-selectionMatch": { backgroundColor: "var(--accent-doux)" },
  ".cm-placeholder": { color: "var(--texte-discret)", fontStyle: "italic" },
  ".cm-specialChar": { color: "var(--danger)" },
  ".cm-ligne-erreur": { backgroundColor: "var(--ligne-erreur)" },
  ".cm-lintRange-error": { backgroundImage: "none", textDecoration: "underline wavy var(--danger)", textUnderlineOffset: "4px" },
  ".cm-gutter-lint": { width: "14px" },
  ".cm-lint-marker-error": { content: "none" },
  ".cm-tooltip": {
    backgroundColor: "var(--fond-dialogue)", color: "var(--texte)", border: "1px solid var(--bordure)",
    borderRadius: "var(--rayon)", boxShadow: "var(--ombre)", overflow: "hidden",
  },
  ".cm-tooltip-lint": { padding: "0", fontFamily: "var(--police-ui)", fontSize: "13px", maxWidth: "460px" },
  ".cm-diagnostic-error": { borderLeft: "3px solid var(--danger)", padding: "8px 12px" },
  ".cm-tooltip.cm-tooltip-autocomplete > ul": { fontFamily: "var(--police-code)", maxHeight: "16em", padding: "4px" },
  ".cm-tooltip.cm-tooltip-autocomplete > ul > li": { padding: "3px 10px 3px 6px", borderRadius: "var(--rayon-petit)", lineHeight: "1.5" },
  ".cm-tooltip-autocomplete ul li[aria-selected]": { backgroundColor: "var(--accent)", color: "var(--accent-texte)" },
  ".cm-tooltip-autocomplete ul li[aria-selected] .cm-completionDetail": { color: "inherit", opacity: "0.8" },
  ".cm-completionDetail": { marginLeft: "1.2em", fontFamily: "var(--police-ui)", fontStyle: "normal", fontSize: "11.5px", color: "var(--texte-discret)" },
  ".cm-completionMatchedText": { textDecoration: "none", fontWeight: "700" },
  ".cm-completionIcon": { opacity: "0.75", width: "1.2em", paddingRight: "0.4em" },
  ".cm-panels": { backgroundColor: "var(--fond-barre)", color: "var(--texte)", borderColor: "var(--bordure)" },
  ".cm-panels-bottom": { borderTop: "1px solid var(--bordure)" },
  ".cm-panel.cm-search": { fontFamily: "var(--police-ui)", padding: "8px 12px" },
  ".cm-panel.cm-search input, .cm-panel.cm-search button": { fontFamily: "var(--police-ui)", borderRadius: "var(--rayon-petit)" },
  ".cm-textfield": { backgroundColor: "var(--fond-champ)", border: "1px solid var(--bordure-forte)", color: "var(--texte)" },
  ".cm-button": { backgroundImage: "none", backgroundColor: "var(--fond-champ)", border: "1px solid var(--bordure-forte)", color: "var(--texte)" },
  ".cm-searchMatch": { backgroundColor: "rgba(250, 200, 0, 0.3)" },
  ".cm-searchMatch-selected": { backgroundColor: "rgba(250, 160, 0, 0.5)" },
});

// Traductions des textes de CodeMirror.
const phrases = EditorState.phrases.of({
  "Find": "Rechercher", "Replace": "Remplacer", "next": "suivant", "previous": "précédent",
  "all": "tout", "match case": "respecter la casse", "by word": "mot entier", "regexp": "expr. régulière",
  "replace": "remplacer", "replace all": "tout remplacer", "close": "fermer",
  "current match": "occurrence actuelle", "on line": "ligne", "Go to line": "Aller à la ligne", "go": "aller",
  "Control character": "Caractère spécial",
});

// Ligne de l'erreur surlignée en rouge.
const marquerErreur = StateEffect.define();
const champErreur = StateField.define({
  create: () => Decoration.none,
  update(deco, tr) {
    for (const e of tr.effects) {
      if (e.is(marquerErreur)) {
        if (e.value === null) return Decoration.none;
        const ligne = tr.state.doc.line(e.value);
        return Decoration.set([Decoration.line({ class: "cm-ligne-erreur" }).range(ligne.from)]);
      }
    }
    return tr.docChanged ? Decoration.none : deco;
  },
  provide: (f) => EditorView.decorations.from(f),
});

/* Auto-complétion : mots-clés, fonctions de Python, noms du fichier, contenu des modules. */
function typeNom(nom) {
  if (/^[A-Z][A-Z0-9_]+$/.test(nom)) return "constant";
  if (/^[A-Z]/.test(nom)) return "class";
  return "function";
}

function sourceCompletion(contexte) {
  const noeud = syntaxTree(contexte.state).resolveInner(contexte.pos, -1);
  if (/String|Comment/.test(noeud.name)) return null;

  const avantImport = contexte.matchBefore(/\b(?:import|from)\s+\w*$/);
  if (avantImport) {
    const mot = contexte.matchBefore(/\w*$/);
    return {
      from: mot.from,
      options: infos.modulesStandards.map((m) => ({ label: m, type: "namespace", detail: "module" })),
      validFor: /^\w*$/,
    };
  }

  const avecPoint = contexte.matchBefore(/[A-Za-z_]\w*\.\w*$/);
  if (avecPoint) {
    const [objet] = avecPoint.text.split(".");
    const noms = infos.modules[objet];
    if (!noms) return null;
    return {
      from: avecPoint.from + objet.length + 1,
      options: noms.map((n) => ({ label: n, type: typeNom(n), detail: objet })),
      validFor: /^\w*$/,
    };
  }

  const mot = contexte.matchBefore(/[A-Za-z_]\w*$/);
  if (!mot) return null;
  if (!contexte.explicit && mot.to - mot.from < 2) return null;
  const debut = mot.text;
  const debutMin = debut.toLowerCase();

  // Pour débuter, on ne propose que les noms qui commencent par ce qui est tapé
  // (sans tenir compte des majuscules), triés : noms du fichier, mots-clés, fonctions.
  const vus = new Set([debut]);
  const groupes = [[], [], []];
  const ajouter = (groupe, label, type, detail) => {
    if (vus.has(label) || !label.toLowerCase().startsWith(debutMin)) return;
    vus.add(label);
    groupes[groupe].push({ label, type, detail });
  };
  // Noms réellement utilisés dans le code (pas dans les commentaires ni les textes).
  syntaxTree(contexte.state).iterate({
    enter(n) {
      if (n.name === "VariableName" && (n.to < mot.from || n.from > mot.to)) {
        const nom = contexte.state.sliceDoc(n.from, n.to);
        if (!infos.fonctions.includes(nom)) ajouter(0, nom, "variable", "");
      }
    },
  });
  for (const m of contexte.state.doc.toString().matchAll(/^\s*from\s+(\w+)\s+import\s+\*/gm)) {
    for (const n of infos.modules[m[1]] || []) ajouter(0, n, typeNom(n), m[1]);
  }
  for (const n of infos.motsCles) ajouter(1, n, "keyword", "mot-clé");
  for (const n of infos.fonctions) ajouter(2, n, typeNom(n), "Python");
  const casse = (o) => (o.label.startsWith(debut) ? 0 : 1);
  const options = groupes.flatMap((g) => g.sort((a, b) => casse(a) - casse(b) || a.label.localeCompare(b.label)));
  if (!options.length) return null;
  return { from: mot.from, options, filter: false };
}

let extensionsEditeur = [];

function creerEditeur() {
  extensionsEditeur = [
        lineNumbers(),
        highlightActiveLineGutter(),
        highlightSpecialChars({ addSpecialChars: /[  ]/g }),
        history(),
        drawSelection(),
        EditorState.allowMultipleSelections.of(false),
        indentUnit.of("    "),
        EditorState.tabSize.of(4),
        indentOnInput(),
        bracketMatching(),
        closeBrackets(),
        autocompletion({ override: [sourceCompletion], icons: true, maxRenderedOptions: 60 }),
        highlightActiveLine(),
        highlightSelectionMatches(),
        python(),
        syntaxHighlighting(styleSyntaxe),
        lintGutter(),
        champErreur,
        phrases,
        placeholder("Écris ton programme ici, puis clique sur Exécuter."),
        keymap.of([...closeBracketsKeymap, ...defaultKeymap, ...searchKeymap, ...historyKeymap,
                   ...completionKeymap, indentWithTab]),
        EditorView.updateListener.of((maj) => {
          if (maj.docChanged) {
            majModification();
            if (erreurAffichee) effacerErreurEditeur();
          }
          if (maj.selectionSet || maj.docChanged) majPosition();
        }),
        themeEditeur,
  ];
  vue = new EditorView({ parent: $("#zone-editeur"), state: EditorState.create({ doc: "", extensions: extensionsEditeur }) });
  docEnregistre = vue.state.doc;
}

function contenu() { return vue.state.doc.toString(); }

function definirContenu(texte) {
  // Nouvel état complet : « Annuler » ne doit pas revenir au fichier précédent.
  vue.setState(EditorState.create({ doc: texte, extensions: extensionsEditeur }));
  erreurAffichee = false;
  docEnregistre = vue.state.doc;
  majModification();
  majPosition();
}

function estModifie() { return !vue.state.doc.eq(docEnregistre); }

/* État du fichier affiché à côté de son nom :
 *   « Pas encore enregistré » : fichier jamais enregistré qui contient du code ;
 *   « Modifié »               : changements depuis le dernier enregistrement ;
 *   « ✓ Enregistré »          : confirmation pendant 2 secondes après un enregistrement. */
let aUnFichier = false;       // le code a-t-il déjà été enregistré dans un fichier ?
let modifPrecedente = false;
let minuteurEnregistre = null;

function majModification() {
  const modifie = estModifie();
  const etiquette = $("#etat-fichier");
  if (modifie) {
    clearTimeout(minuteurEnregistre);
    minuteurEnregistre = null;
    etiquette.className = "etiquette-fichier";
    etiquette.textContent = aUnFichier ? "Modifié" : "Pas encore enregistré";
    etiquette.title = aUnFichier
      ? "Tes dernières modifications ne sont pas enregistrées."
      : "Ce programme n'est enregistré dans aucun fichier.";
    etiquette.hidden = false;
  } else if (!minuteurEnregistre) {
    etiquette.hidden = true;
  }
  $("#btn-enregistrer").classList.toggle("a-enregistrer", modifie);
  if (modifie !== modifPrecedente) {
    modifPrecedente = modifie;
    api.signaler_modification(modifie);
  }
}

function confirmerEnregistrement() {
  const etiquette = $("#etat-fichier");
  clearTimeout(minuteurEnregistre);
  etiquette.className = "etiquette-fichier ok";
  etiquette.textContent = "Enregistré";
  etiquette.title = "";
  etiquette.hidden = false;
  minuteurEnregistre = setTimeout(() => {
    minuteurEnregistre = null;
    majModification();
  }, 2000);
}

function marquerEnregistre(nom) {
  aUnFichier = true;
  docEnregistre = vue.state.doc;
  if (nom) $("#nom-fichier").textContent = nom;
  majModification();
}

function majPosition() {
  const pos = vue.state.selection.main.head;
  const ligne = vue.state.doc.lineAt(pos);
  $("#position").textContent = `Ligne ${ligne.number}, colonne ${pos - ligne.from + 1}`;
}

let erreurAffichee = false;
function afficherErreurEditeur(info) {
  const n = Math.min(Math.max(1, info.ligne), vue.state.doc.lines);
  const ligne = vue.state.doc.line(n);
  const debut = ligne.from + (ligne.text.length - ligne.text.trimStart().length);
  const message = info.explication + (info.conseil ? "\n\n" + info.conseil : "");
  vue.dispatch(setDiagnostics(vue.state, [{ from: debut, to: Math.max(debut, ligne.to), severity: "error", message }]));
  vue.dispatch({ effects: [marquerErreur.of(n), EditorView.scrollIntoView(ligne.from, { y: "center" })] });
  erreurAffichee = true;
}

function effacerErreurEditeur() {
  erreurAffichee = false;
  vue.dispatch(setDiagnostics(vue.state, []));
  vue.dispatch({ effects: marquerErreur.of(null) });
}

function allerALigne(n) {
  const ligne = vue.state.doc.line(Math.min(Math.max(1, n), vue.state.doc.lines));
  vue.dispatch({ selection: { anchor: ligne.from + (ligne.text.length - ligne.text.trimStart().length) },
                 effects: EditorView.scrollIntoView(ligne.from, { y: "center" }) });
  vue.focus();
}

/* ------------------------------------------------------------------ *
 * Console                                                             *
 * ------------------------------------------------------------------ */
const sortie = $("#sortie");
const MAX_CARACTERES_CONSOLE = 300000;
let caracteresConsole = 0;
let blocTexte = null;

function defilerEnBas() { sortie.scrollTop = sortie.scrollHeight; }

function viderConsole() {
  sortie.innerHTML = "";
  blocTexte = null;
  caracteresConsole = 0;
  saisie = null;
}

function insererDansConsole(noeud) {
  const ligneSaisie = saisie && saisie.closest(".ligne-saisie");
  if (ligneSaisie && ligneSaisie.parentElement === sortie) sortie.insertBefore(noeud, ligneSaisie);
  else sortie.appendChild(noeud);
}

function ecrireTexte(texte, classe) {
  if (!texte) return;
  const enBas = sortie.scrollHeight - sortie.scrollTop - sortie.clientHeight < 40;
  if (!blocTexte || blocTexte.dataset.classe !== (classe || "") || !blocTexte.isConnected) {
    blocTexte = document.createElement("span");
    blocTexte.dataset.classe = classe || "";
    if (classe) blocTexte.className = classe;
    insererDansConsole(blocTexte);
  }
  blocTexte.appendChild(document.createTextNode(texte));
  caracteresConsole += texte.length;
  // On efface le début si le programme affiche énormément de texte.
  while (caracteresConsole > MAX_CARACTERES_CONSOLE && sortie.firstChild && sortie.firstChild !== blocTexte) {
    caracteresConsole -= (sortie.firstChild.textContent || "").length;
    sortie.removeChild(sortie.firstChild);
  }
  if (enBas) defilerEnBas();
}

function ligneInfo(texte, classe = "") {
  const d = document.createElement("div");
  d.className = "ligne-info " + classe;
  d.textContent = texte;
  blocTexte = null;
  insererDansConsole(d);
  defilerEnBas();
}

/** Met en forme du texte en reconnaissant les morceaux de code : « nom », print(...), from math import sqrt… */
const MOTIF_CODE = /(«\s[^»]+?\s»|\b[\w.]+\((?:[^()]|\([^()]*\))*\)|\b(?:from|import)\s\w+(?:\simport\s\w+)?)/g;
function avecCode(element, texte) {
  texte.split(MOTIF_CODE).forEach((morceau, i) => {
    if (!morceau) return;
    if (i % 2 === 0) return element.append(document.createTextNode(morceau)); // texte normal
    const c = document.createElement("code");
    c.textContent = morceau.startsWith("«") ? morceau.slice(2, -2) : morceau;
    element.append(c);
  });
}

function carteErreur(info) {
  const carte = document.createElement("div");
  carte.className = "carte-erreur";
  const entete = document.createElement("div");
  entete.className = "entete";
  entete.innerHTML = icone("alerte");
  // Nom Python de l'erreur (ex. SyntaxError), puis sa traduction.
  const nomType = info.type || (info.original || "").split(":")[0].trim();
  if (/^[A-Za-z_][\w.]*$/.test(nomType)) {
    const groupe = document.createElement("span");
    const type = document.createElement("code");
    type.className = "type-erreur";
    type.textContent = nomType;
    groupe.append(type, "\u00a0:");
    entete.appendChild(groupe);
  }
  const titre = document.createElement("strong");
  titre.textContent = info.categorie || "Erreur";
  entete.appendChild(titre);
  if (info.ligne) {
    if (info.fichierCourant) {
      const lien = document.createElement("button");
      lien.className = "lien-ligne";
      lien.textContent = "ligne " + info.ligne;
      lien.title = "Aller à cette ligne";
      lien.onclick = () => allerALigne(info.ligne);
      entete.appendChild(lien);
    } else {
      const s = document.createElement("span");
      s.textContent = `ligne ${info.ligne}` + (info.nomFichier ? ` du fichier « ${info.nomFichier} »` : "");
      entete.appendChild(s);
    }
  }
  if (info.fonction) {
    const f = document.createElement("span");
    f.className = "contexte";
    f.textContent = `dans la fonction ${info.fonction}()`;
    entete.appendChild(f);
  }
  carte.appendChild(entete);

  if (info.code && info.code.trim()) {
    const code = document.createElement("div");
    code.className = "code";
    code.textContent = info.code.trim();
    carte.appendChild(code);
  }
  const expl = document.createElement("p");
  expl.className = "explication";
  avecCode(expl, info.explication || "");
  carte.appendChild(expl);
  if (info.conseil) {
    const conseil = document.createElement("div");
    conseil.className = "conseil";
    conseil.innerHTML = icone("conseil");
    const texte = document.createElement("span");
    avecCode(texte, info.conseil);
    conseil.appendChild(texte);
    carte.appendChild(conseil);
  }
  if (info.original) {
    const d = document.createElement("details");
    d.innerHTML = "<summary>Message Python d'origine</summary><code></code>";
    $("code", d).textContent = info.original;
    carte.appendChild(d);
  }
  blocTexte = null;
  insererDansConsole(carte);
  defilerEnBas();
}

function afficherSaisie() {
  const ligne = document.createElement("span");
  ligne.className = "ligne-saisie";
  saisie = document.createElement("input");
  saisie.type = "text";
  saisie.spellcheck = false;
  saisie.autocomplete = "off";
  saisie.setAttribute("aria-label", "Réponse au programme");
  saisie.addEventListener("keydown", (e) => {
    if (e.key !== "Enter") return;
    e.preventDefault();
    const valeur = saisie.value;
    saisie.value = "";
    blocTexte = null;
    ecrireTexte(valeur, "saisie-utilisateur");
    ecrireTexte("\n");
    api.envoyer(valeur);
  });
  // Curseur épais et bleu : l'élève voit tout de suite qu'il doit taper sa réponse.
  const champ = document.createElement("span");
  champ.className = "champ-saisie";
  const curseur = document.createElement("span");
  curseur.className = "curseur-saisie";
  curseur.setAttribute("aria-hidden", "true");
  champ.append(saisie, curseur);
  const placer = () => placerCurseur(saisie, curseur);
  for (const ev of ["input", "keydown", "keyup", "click", "focus", "blur", "select", "scroll"]) {
    saisie.addEventListener(ev, () => requestAnimationFrame(placer));
  }
  ligne.appendChild(champ);
  sortie.appendChild(ligne);
  placer();
}

const mesureTexte = document.createElement("canvas").getContext("2d");
function placerCurseur(champ, curseur) {
  if (!champ.isConnected) return;
  const style = getComputedStyle(champ);
  mesureTexte.font = `${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
  const debut = champ.selectionStart ?? champ.value.length;
  const x = mesureTexte.measureText(champ.value.slice(0, debut)).width - champ.scrollLeft;
  curseur.style.transform = `translateX(${Math.max(0, Math.min(x, champ.clientWidth - 3))}px)`;
  curseur.classList.toggle("cache", champ.selectionStart !== champ.selectionEnd);
  curseur.classList.toggle("actif", document.activeElement === champ);
  // Relance le clignotement : le curseur reste allumé pendant qu'on tape.
  curseur.style.animation = "none";
  void curseur.offsetWidth;
  curseur.style.animation = "";
}

function retirerSaisie() {
  if (saisie && saisie.closest(".ligne-saisie")) saisie.closest(".ligne-saisie").remove();
  saisie = null;
}

sortie.addEventListener("mouseup", () => {
  if (saisie && !window.getSelection().toString()) saisie.focus();
});

$("#btn-effacer").onclick = () => {
  const avaitSaisie = !!saisie;
  viderConsole();
  if (avaitSaisie) { afficherSaisie(); saisie.focus(); }
};

function definirEtat(genre, texte) {
  const etat = $("#etat");
  etat.hidden = !genre;
  etat.className = "etat " + (genre || "");
  etat.textContent = texte || "";
}

/* ------------------------------------------------------------------ *
 * Actions                                                             *
 * ------------------------------------------------------------------ */
async function confirmerAbandon() {
  if (!estModifie()) return true;
  const nom = $("#nom-fichier").textContent;
  const choix = await demander(
    "Enregistrer les modifications ?",
    `Le fichier « ${nom} » contient des modifications qui ne sont pas enregistrées.`,
    [
      { cle: null, texte: "Annuler", style: "lien" },
      { cle: "abandonner", texte: "Ne pas enregistrer" },
      { cle: "enregistrer", texte: "Enregistrer", style: "principal" },
    ],
  );
  if (choix === "enregistrer") return await enregistrer();
  return choix === "abandonner";
}

async function nouveau() {
  if (!(await confirmerAbandon())) return;
  const r = await api.nouveau();
  aUnFichier = false;
  $("#nom-fichier").textContent = r.nom;
  definirContenu("");
  vue.focus();
}

async function ouvrir() {
  if (!(await confirmerAbandon())) return;
  const r = await api.ouvrir();
  if (!r) return;
  if (r.erreur) return notifier(r.erreur, "erreur");
  aUnFichier = true;
  $("#nom-fichier").textContent = r.nom;
  definirContenu(r.contenu);
  vue.focus();
}

async function enregistrer(sous = false) {
  const r = sous ? await api.enregistrer_sous(contenu()) : await api.enregistrer(contenu());
  if (!r) return false;
  if (r.erreur) { notifier(r.erreur, "erreur"); return false; }
  marquerEnregistre(r.nom);
  confirmerEnregistrement();
  return true;
}

async function executer() {
  if (dialogueOuvert) return;
  if (enCours) await arreter();
  if (vue.state.doc.length === 0) return notifier("Le programme est vide : écris d'abord du code.", "erreur");
  effacerErreurEditeur();
  viderConsole();
  const r = await api.executer(contenu());
  if (r.erreur) return notifier(r.erreur, "erreur");
  if (r.enregistre) marquerEnregistre(r.nom);
  enCours = true;
  $("#btn-executer").hidden = true;
  $("#btn-arreter").hidden = false;
  definirEtat("en-cours", "En cours");
  ligneInfo("Exécution de " + r.nom);
  afficherSaisie();
  saisie.focus({ preventScroll: true });
}

async function arreter() {
  if (enCours) await api.arreter();
}

function finExecution(info) {
  enCours = false;
  retirerSaisie();
  $("#btn-executer").hidden = false;
  $("#btn-arreter").hidden = true;
  if (info.arrete) {
    definirEtat("arrete", "Arrêté");
    ligneInfo("Programme arrêté", "fin");
  } else if (info.code === 0) {
    definirEtat("termine", "Terminé");
    ligneInfo("Programme terminé", "fin");
  } else {
    definirEtat("erreur", "Erreur");
  }
  if (document.activeElement === document.body || !document.activeElement) vue.focus();
}

/* Appelée par Python avec la sortie du programme. */
function recevoir(evenements) {
  for (const [genre, valeur] of evenements) {
    if (genre === "texte") ecrireTexte(valeur);
    else if (genre === "erreur") {
      carteErreur(valeur);
      if (valeur.fichierCourant && valeur.ligne) afficherErreurEditeur(valeur);
    } else if (genre === "fin") finExecution(valeur);
  }
  return true;
}

/* Appelée par Python quand on ferme la fenêtre avec des modifications non enregistrées. */
async function demanderFermeture() {
  if (await confirmerAbandon()) api.quitter();
}

/* ------------------------------------------------------------------ *
 * Réglages                                                            *
 * ------------------------------------------------------------------ */
const requeteSombre = window.matchMedia("(prefers-color-scheme: dark)");

function appliquerReglages() {
  const r = reglages;
  document.documentElement.style.setProperty("--taille-code", r.taille_police + "px");
  const theme = r.theme === "auto" ? (requeteSombre.matches ? "sombre" : "clair") : r.theme;
  document.documentElement.dataset.theme = theme;
  const espace = $("#espace-travail");
  espace.classList.toggle("console-bas", r.position_console !== "droite");
  espace.classList.toggle("console-droite", r.position_console === "droite");
  $("#zone-console").style.setProperty("--part-console", (r.proportion_console * 100).toFixed(1) + "%");
  majZoom();
  majBoutonConsole();
  document.querySelectorAll("#choix-theme button").forEach((b) => {
    b.classList.toggle("actif", b.dataset.valeur === r.theme);
    b.setAttribute("aria-checked", b.dataset.valeur === r.theme);
  });
  if (vue) vue.requestMeasure();
}

/* Bouton à côté de la corbeille : il montre où la console va aller. */
function majBoutonConsole() {
  const bouton = $("#btn-position-console");
  const cible = reglages.position_console === "droite" ? "bas" : "droite";
  if (bouton.dataset.cible === cible) return;
  bouton.dataset.cible = cible;
  bouton.dataset.aide = cible === "droite" ? "Mettre la console à droite" : "Mettre la console en bas";
  bouton.setAttribute("aria-label", bouton.dataset.aide);
  bouton.dataset.icone = "console-" + cible;
  bouton.innerHTML = icone(bouton.dataset.icone);
}
document.querySelectorAll("#choix-theme button").forEach((b) =>
  (b.onclick = () => changerReglages({ theme: b.dataset.valeur })));
$("#btn-position-console").onclick = () =>
  changerReglages({ position_console: reglages.position_console === "droite" ? "bas" : "droite" });

/* Taille du texte : curseur de zoom dans la barre d'état (14 px = 100 %). */
const TAILLE_NORMALE = 14;
function majZoom() {
  $("#zoom-curseur").value = reglages.taille_police;
  $("#zoom-valeur").textContent = Math.round(reglages.taille_police / TAILLE_NORMALE * 100) + " %";
}
$("#zoom-curseur").addEventListener("input", (e) => changerReglages({ taille_police: +e.target.value }));
$("#zoom-moins").onclick = () => changerTaille(-1);
$("#zoom-plus").onclick = () => changerTaille(+1);
$("#zoom-valeur").onclick = () => changerTaille(null);
requeteSombre.addEventListener("change", appliquerReglages);

let minuteurReglages = null;
function changerReglages(changements, enregistrerTout = false) {
  Object.assign(reglages, changements);
  appliquerReglages();
  clearTimeout(minuteurReglages);
  minuteurReglages = setTimeout(() => api.changer_reglages(changements), enregistrerTout ? 0 : 250);
}

function changerTaille(delta) {
  const taille = delta === null ? TAILLE_NORMALE : Math.max(8, Math.min(40, reglages.taille_police + delta));
  changerReglages({ taille_police: taille });
}


/* Redimensionnement de la console avec le séparateur. */
(function () {
  const sep = $("#separateur");
  sep.addEventListener("pointerdown", (e) => {
    e.preventDefault();
    sep.setPointerCapture(e.pointerId);
    sep.classList.add("glisse");
    const droite = reglages.position_console === "droite";
    document.body.classList.add("redimensionne");
    document.body.classList.toggle("horizontal", droite);
    const zone = $("#espace-travail").getBoundingClientRect();
    const bouger = (ev) => {
      const p = droite ? (zone.right - ev.clientX) / zone.width : (zone.bottom - ev.clientY) / zone.height;
      reglages.proportion_console = Math.max(0.15, Math.min(0.85, p));
      appliquerReglages();
    };
    const finir = () => {
      sep.classList.remove("glisse");
      document.body.classList.remove("redimensionne", "horizontal");
      sep.removeEventListener("pointermove", bouger);
      api.changer_reglages({ proportion_console: reglages.proportion_console });
    };
    sep.addEventListener("pointermove", bouger);
    sep.addEventListener("pointerup", finir, { once: true });
  });
})();

/* ------------------------------------------------------------------ *
 * Raccourcis clavier                                                  *
 * ------------------------------------------------------------------ */
// Zoom avec Cmd/Ctrl et + ou − : +1, −1, ou 0 si ce n'est pas une touche de zoom.
// Avec Cmd enfoncé, macOS donne parfois le caractère non majuscule : sur un clavier
// suisse, « + » (Maj+1) arrive comme « 1 » avec Maj. On accepte donc aussi Maj+1.
function toucheZoom(e) {
  if (e.key === "+" || e.key === "=" || e.code === "NumpadAdd") return +1;
  if (e.shiftKey && (e.key === "1" || e.code === "Digit1")) return +1;
  if (e.key === "-" || e.key === "_" || e.code === "NumpadSubtract") return -1;
  return 0;
}

document.addEventListener("keydown", (e) => {
  const mod = MAC() ? e.metaKey : e.ctrlKey;
  const k = e.key.toLowerCase();
  let action = null;
  if (e.key === "Escape" && dialogueOuvert) action = () => fermerDialogue();
  else if (e.key === "F5" && e.shiftKey) action = arreter;
  else if (e.key === "F5" || (mod && e.key === "Enter")) action = executer;
  else if (mod && (k === "." || e.key === "F2")) action = arreter;
  else if (mod && !e.altKey && toucheZoom(e)) action = () => changerTaille(toucheZoom(e));
  else if (mod && !e.altKey) {
    action = {
      n: nouveau, o: ouvrir, s: () => enregistrer(e.shiftKey),
      "0": () => { if (!e.shiftKey) changerTaille(null); }, r: () => {}, p: () => {},
    }[k] || null;
  }
  if (dialogueOuvert && action && e.key !== "Escape") return; // pas de raccourcis derrière un dialogue
  if (action) {
    e.preventDefault();
    e.stopPropagation();
    action();
  }
}, true);

$("#btn-nouveau").onclick = nouveau;
$("#btn-ouvrir").onclick = ouvrir;
$("#btn-enregistrer").onclick = () => enregistrer();
$("#btn-executer").onclick = executer;
$("#btn-arreter").onclick = arreter;
document.addEventListener("contextmenu", (e) => {
  if (!e.target.closest(".cm-content, #sortie, input")) e.preventDefault();
});

/* ------------------------------------------------------------------ *
 * Démarrage                                                           *
 * ------------------------------------------------------------------ */
async function demarrer() {
  api = window.pywebview.api;
  infos = await api.demarrer();
  reglages = infos.reglages;
  document.body.classList.add("os-" + infos.plateforme);
  $("#info-python").textContent = `Squamata ${infos.version} · Python ${infos.python}`;
  placerIcones();
  appliquerReglages();
  creerEditeur();
  if (infos.fichier && infos.fichier.erreur) notifier(infos.fichier.erreur, "erreur");
  else if (infos.fichier) {
    aUnFichier = infos.fichier.aUnFichier !== false; // false : brouillon de la version web
    $("#nom-fichier").textContent = infos.fichier.nom;
    definirContenu(infos.fichier.contenu);
  }
  document.body.classList.add("pret");
  vue.focus();
}

// contenu : utilisé par la version web pour garder un brouillon dans le navigateur.
window.squamata = { recevoir, demanderFermeture, contenu };

if (window.pywebview && window.pywebview.api && window.pywebview.api.demarrer) demarrer();
else window.addEventListener("pywebviewready", demarrer, { once: true });
