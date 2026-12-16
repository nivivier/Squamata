/* Squama — logique de l'interface.
 *
 * Communication avec Python :
 *   - JS → Python : await api.nom_methode(...)  (voir squama/interface.py, classe Api)
 *   - Python → JS : window.squama.recevoir(...), window.squama.demanderFermeture()
 */
"use strict";

const {
  EditorState, EditorView, Compartment, StateEffect, StateField, Decoration, keymap, lineNumbers,
  highlightActiveLine, highlightActiveLineGutter, drawSelection, highlightSpecialChars,
  history, defaultKeymap, historyKeymap, indentWithTab, indentOnInput, bracketMatching, indentUnit,
  syntaxHighlighting, HighlightStyle, syntaxTree, autocompletion, completionKeymap, closeBrackets,
  closeBracketsKeymap, searchKeymap, highlightSelectionMatches, setDiagnostics, lintGutter, python, tags: t,
  lineComment, lineUncomment, toggleComment, undo, redo, undoDepth, redoDepth,
} = CM;

let api = null;          // pont vers Python (pywebview.api)
let infos = null;        // informations données par Python au démarrage
let reglages = {};
let vue = null;          // l'éditeur CodeMirror
let enCours = false;
let saisie = null;       // champ de saisie pour input()
let dialogueOuvert = null;

const $ = (sel, racine = document) => racine.querySelector(sel);

/** Nouvel élément HTML. Texte seulement (jamais innerHTML) : il peut contenir un nom de fichier. */
function creer(balise, classe = "", texte = "") {
  const el = document.createElement(balise);
  if (classe) el.className = classe;
  if (texte) el.textContent = texte;
  return el;
}
const MAC = () => infos && infos.plateforme === "mac";

/* ------------------------------------------------------------------ *
 * Icônes (dessins inspirés de Lucide, licence ISC)                   *
 * ------------------------------------------------------------------ */
const ICONES = {
  nouveau: '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/><path d="M14 2v4a2 2 0 0 0 2 2h4"/><path d="M9 15h6"/><path d="M12 18v-6"/>',
  ouvrir: '<path d="m6 14 1.5-2.9A2 2 0 0 1 9.24 10H20a2 2 0 0 1 1.94 2.5l-1.54 6a2 2 0 0 1-1.95 1.5H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h3.9a2 2 0 0 1 1.69.9l.81 1.2a2 2 0 0 0 1.67.9H18a2 2 0 0 1 2 2v2"/>',
  enregistrer: '<path d="M15.2 3a2 2 0 0 1 1.4.6l3.8 3.8a2 2 0 0 1 .6 1.4V19a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z"/><path d="M17 21v-7a1 1 0 0 0-1-1H8a1 1 0 0 0-1 1v7"/><path d="M7 3v4a1 1 0 0 0 1 1h7"/>',
  "enregistrer-sous": '<path d="M12 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h10.2a2 2 0 0 1 1.4.6l3.8 3.8a2 2 0 0 1 .6 1.4V10"/><path d="M7 21v-7a1 1 0 0 1 1-1h4"/><path d="M7 3v4a1 1 0 0 0 1 1h7"/><path d="M21.4 14.6a1.6 1.6 0 0 0-2.3-2.3l-5.2 5.2a2 2 0 0 0-.5.9L13 21l2.6-.4a2 2 0 0 0 .9-.5z"/>',
  fermer: '<path d="M18 6 6 18"/><path d="m6 6 12 12"/>',
  repere: '<path d="M20 10c0 4.993-5.539 10.193-7.399 11.799a1 1 0 0 1-1.202 0C9.539 20.193 4 14.993 4 10a8 8 0 0 1 16 0"/><circle cx="12" cy="10" r="3"/>',
  terminal: '<path d="m7 11 2-2-2-2"/><path d="M11 13h4"/><rect width="18" height="18" x="3" y="3" rx="2" ry="2"/>',
  chevron: '<path d="m6 9 6 6 6-6"/>',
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
  annuler: '<path d="M9 14 4 9l5-5"/><path d="M4 9h10.5a5.5 5.5 0 0 1 0 11H11"/>',
  refaire: '<path d="m15 14 5-5-5-5"/><path d="M20 9H9.5a5.5 5.5 0 0 0 0 11H13"/>',
  "fichiers-colonne": '<rect width="18" height="18" x="3" y="3" rx="2"/><path d="M9 3v18"/>',
  "fichiers-onglets": '<rect width="18" height="18" x="3" y="3" rx="2"/><path d="M3 9h18"/>',
  "mise-a-jour": '<circle cx="12" cy="12" r="10"/><path d="m16 12-4-4-4 4"/><path d="M12 16V8"/>',
  "plein-ecran": '<path d="M8 3H5a2 2 0 0 0-2 2v3"/><path d="M21 8V5a2 2 0 0 0-2-2h-3"/><path d="M3 16v3a2 2 0 0 0 2 2h3"/><path d="M16 21h3a2 2 0 0 0 2-2v-3"/>',
  auto: '<rect width="20" height="14" x="2" y="3" rx="2"/><path d="M8 21h8"/><path d="M12 17v4"/>',
  clair: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2"/><path d="M12 20v2"/><path d="m4.93 4.93 1.41 1.41"/><path d="m17.66 17.66 1.41 1.41"/><path d="M2 12h2"/><path d="M20 12h2"/><path d="m6.34 17.66-1.41 1.41"/><path d="m19.07 4.93-1.41 1.41"/>',
  sombre: '<path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/>',
  squama: '<path transform="translate(-3.9 -4)" d="M21.5 9.5c-1.6-1.4-3.6-2-5.6-2-3.4 0-5.9 1.9-5.9 4.6 0 5.7 11.8 3.1 11.8 8.3 0 2.6-2.5 4.1-5.8 4.1-2.3 0-4.4-.8-6-2.3"/>',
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
  if (/^F\d/.test(r)) return r;
  if (r.startsWith("Maj+")) return MAC() ? "⇧⌘" + r.slice(4) : "Ctrl+Maj+" + r.slice(4);
  return MAC() ? "⌘" + r : "Ctrl+" + r;
}

let bulleBloquee = null;
document.addEventListener("mouseover", (e) => {
  // Écran tactile : pas de survol, la bulle apparaîtrait au toucher et resterait affichée.
  if (ecranTactile()) return;
  const cible = e.target.closest("[data-aide]");
  clearTimeout(minuteurBulle);
  if (cible !== bulleBloquee) bulleBloquee = null;
  if (!cible || bulleBloquee) { bulle.classList.remove("visible"); return; }
  minuteurBulle = setTimeout(() => {
    const r = cible.dataset.raccourci;
    // Texte seulement (jamais innerHTML) : l'aide peut contenir un nom de fichier.
    bulle.textContent = cible.dataset.aide;
    if (r) {
      bulle.appendChild(creer("kbd", "", texteRaccourci(r)));
    }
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
  const n = creer("div", "notification " + genre);
  n.innerHTML = icone(genre === "erreur" ? "alerte" : "ok");
  n.appendChild(creer("span", "", texte));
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

/* Sans bouton « Fermer » : un clic à côté ferme la fenêtre « À propos » (Échap aussi). */
$("#voile").addEventListener("click", (e) => {
  if (e.target === e.currentTarget && dialogueOuvert && dialogueOuvert.classList.contains("a-propos")) fermerDialogue();
});

function fermerDialogue() {
  const voile = $("#voile");
  if (dialogueOuvert && dialogueOuvert.quandFerme) dialogueOuvert.quandFerme();
  voile.hidden = true;
  voile.innerHTML = "";
  dialogueOuvert = null;
  // Écran tactile : le focus ouvrirait le clavier alors que l'élève n'a pas touché le code.
  if (vue && !ecranTactile()) vue.focus();
}

/** Pose une question. boutons : [{cle, texte, style}]. Renvoie la clé choisie (null si annulé). */
function demander(titre, message, boutons) {
  return new Promise((resoudre) => {
    const d = creer("div", "dialogue question");
    d.setAttribute("role", "alertdialog");
    d.innerHTML = `<h2></h2><p></p><div class="pied-dialogue"><span class="espace"></span></div>`;
    $("h2", d).textContent = titre;
    $("p", d).textContent = message;
    const pied = $(".pied-dialogue", d);
    let choisi = null;
    for (const b of boutons) {
      const bouton = creer("button", "bouton " + (b.style || ""), b.texte);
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
  // Un peu de place sous la dernière ligne, sans plus : une grande marge (40 % de l'écran)
  // faisait apparaître l'ascenseur dès cinq ou six lignes.
  ".cm-content": { padding: "10px 0 4.8em", caretColor: "var(--code-curseur)" },
  ".cm-line": { padding: "0 16px 0 6px" },
  ".cm-cursor, .cm-dropCursor": { borderLeftColor: "var(--code-curseur)", borderLeftWidth: "2px" },
  "&.cm-focused > .cm-scroller > .cm-selectionLayer .cm-selectionBackground, .cm-selectionBackground, ::selection":
    { backgroundColor: "var(--code-selection) !important" },
  ".cm-activeLine": { backgroundColor: "var(--code-ligne-active)" },
  ".cm-gutters": { backgroundColor: "var(--code-fond)", color: "var(--code-gouttiere)", border: "none", paddingLeft: "8px" },
  ".cm-lineNumbers .cm-gutterElement": { padding: "0 10px 0 6px", minWidth: "32px" },
  ".cm-activeLineGutter": { backgroundColor: "transparent", color: "var(--texte)" },
  // Pas de cadre autour de la parenthèse : ses bords se mêlaient au curseur placé juste à côté.
  ".cm-matchingBracket": { backgroundColor: "var(--accent-doux)", boxShadow: "inset 0 -2px 0 var(--accent)", borderRadius: "2px 2px 0 0" },
  ".cm-selectionMatch": { backgroundColor: "var(--accent-doux)" },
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
  // Rechercher / remplacer : deux lignes alignées (grille), tailles et marges de l'interface
  // (CodeMirror met par défaut un texte à 70 % et des champs de 17 px de haut).
  ".cm-panel.cm-search": {
    fontFamily: "var(--police-ui)", padding: "10px 52px 10px 18px",
    display: "grid", gridTemplateColumns: "minmax(140px, 260px) repeat(3, auto)",
    justifyContent: "start", alignItems: "center", gap: "8px",
  },
  ".cm-panel.cm-search input, .cm-panel.cm-search button": {
    fontFamily: "var(--police-ui)", fontSize: "13px", height: "28px", margin: "0",
    borderRadius: "var(--rayon-petit)", boxSizing: "border-box",
  },
  ".cm-panel.cm-search .cm-textfield": { width: "100%", padding: "0 9px" },
  ".cm-panel.cm-search .cm-button": { padding: "0 12px", whiteSpace: "nowrap" },
  ".cm-panel.cm-search .cm-button:hover": { backgroundColor: "var(--fond-survol)" },
  ".cm-panel.cm-search [name=replace], .cm-panel.cm-search [name=replaceAll]": { gridRow: "2" },
  ".cm-panel.cm-search input[name=replace]": { gridColumn: "1" },
  // Recherche simplifiée : pas d'options « casse », « expression régulière », « mot entier ».
  ".cm-panel.cm-search label, .cm-panel.cm-search br": { display: "none" },
  // Croix de fermeture : centrée en hauteur, à 16 px du bord droit (comme les icônes de la console).
  ".cm-panel.cm-search [name=close]": {
    top: "50%", right: "16px", transform: "translateY(-50%)", width: "28px", height: "28px",
    padding: "0", fontSize: "20px", lineHeight: "1", color: "var(--texte-doux)",
    borderRadius: "var(--rayon-petit)", cursor: "default",
  },
  ".cm-panel.cm-search [name=close]:hover": { backgroundColor: "var(--fond-survol)", color: "var(--texte)" },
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

let fonctionsPython = new Set();  // rempli au démarrage (infos.fonctions)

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
        if (!fonctionsPython.has(nom)) ajouter(0, nom, "variable", "");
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
/* Taille du texte : elle vient de la variable CSS --taille-code, que CodeMirror ne surveille pas.
   Changer le thème de l'éditeur l'oblige à remesurer ses lignes ; sinon les numéros de ligne
   gardent l'ancien espacement (visible en plein écran, où rien d'autre ne bouge). */
const compartimentTaille = new Compartment();
let tailleMesuree = null;

/* Guides d'indentation : un trait très pâle par niveau, au début des lignes indentées.
   Une ligne vide prend le niveau de ses voisines, pour que les traits ne soient pas coupés. */
function decorationsGuides(doc) {
  const niveaux = [];
  for (let i = 1; i <= doc.lines; i++) {
    const texte = doc.line(i).text;
    niveaux.push(texte.trim() ? Math.floor((texte.length - texte.trimStart().length) / 4) : null);
  }
  let precedent = 0;
  const avant = niveaux.map((n) => (n === null ? precedent : (precedent = n)));
  let suivant = 0;
  for (let i = niveaux.length - 1; i >= 0; i--) {
    if (niveaux[i] === null) niveaux[i] = Math.min(avant[i], suivant);
    else suivant = niveaux[i];
  }
  const decos = [];
  niveaux.forEach((n, i) => {
    if (n > 0) decos.push(Decoration.line({ attributes: { class: "guides", style: "--niveaux:" + n } }).range(doc.line(i + 1).from));
  });
  return Decoration.set(decos);
}
const guidesIndentation = StateField.define({
  create: (etat) => decorationsGuides(etat.doc),
  update: (decos, tr) => (tr.docChanged ? decorationsGuides(tr.state.doc) : decos),
  provide: (champ) => EditorView.decorations.from(champ),
});

/* Fichier glissé sur la fenêtre : le navigateur ne doit pas l'afficher à la place de la page.
   L'application de bureau l'ouvre dans un onglet (voir _fichiers_deposes dans interface.py). */
const contientDesFichiers = (e) => !!e.dataTransfer && [...e.dataTransfer.types].includes("Files");
for (const type of ["dragover", "drop"]) {
  document.addEventListener(type, (e) => { if (contientDesFichiers(e)) e.preventDefault(); });
}

function creerEditeur() {
  extensionsEditeur = [
    // L'éditeur collerait sinon le contenu du fichier glissé dans le programme affiché.
    EditorView.domEventHandlers({ drop: (e) => contientDesFichiers(e) }),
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
    keymap.of([...closeBracketsKeymap, ...defaultKeymap, ...searchKeymap, ...historyKeymap,
               ...completionKeymap, indentWithTab,
               // Commenter : Ctrl/Cmd + / est déjà dans defaultKeymap, mais sur un clavier
               // suisse, « / » se tape Maj + 7, et CodeMirror le lit comme Maj + 7 (Chrome,
               // Edge) ou comme Maj + / (Safari et l'app Mac : code de touche de « / »).
               { key: "Mod-Shift-7", run: toggleComment },
               { key: "Mod-Shift-/", run: toggleComment }]),
    EditorView.updateListener.of((maj) => {
      if (maj.transactions.length) majHistorique();
      if (maj.docChanged) {
        actif.modifieDepuisRappel = true;
        if (!actif.dernierRappel) actif.dernierRappel = Date.now();
        majModification();
        if (actif.erreur) effacerErreurEditeur();
      }
    }),
    themeEditeur,
    compartimentTaille.of([]),
    guidesIndentation,
  ];
  vue = new EditorView({ parent: $("#editeur"), state: EditorState.create({ doc: "", extensions: extensionsEditeur }) });
}

/* ------------------------------------------------------------------ *
 * Onglets : un onglet par fichier ouvert                              *
 * ------------------------------------------------------------------ */
/* Une seule zone d'édition, mais chaque onglet garde son propre état
 * (texte, historique d'annulation, sélection, erreur affichée).
 * ref : ce qui désigne son fichier pour Python (le chemin), null s'il n'a jamais été enregistré. */
let onglets = [];
let actif = null;           // onglet affiché
let ongletExecute = null;   // onglet dont le programme tourne (ou a tourné en dernier)
let numeroOnglet = 0;

function creerOnglet({ nom = "sans titre", contenu = "", ref = null, aUnFichier = !!ref } = {}) {
  const etat = EditorState.create({ doc: contenu, extensions: extensionsEditeur });
  const o = { id: ++numeroOnglet, nom, ref, aUnFichier, etat, docEnregistre: etat.doc, erreur: false, defilement: 0 };
  onglets.push(o);
  return o;
}

/** L'état d'éditeur à jour d'un onglet (celui de la zone d'édition pour l'onglet affiché). */
function etatDe(o) { return o === actif ? vue.state : o.etat; }

/** Applique des transactions CodeMirror à un onglet, qu'il soit affiché ou non. */
function modifierOnglet(o, ...specs) {
  if (o === actif) for (const s of specs) vue.dispatch(s);
  else for (const s of specs) o.etat = o.etat.update(s).state;
}

/** Onglet d'un fichier : par sa référence, ou à défaut par son nom s'il est le seul sans
    référence à le porter (version web après un rechargement : onglets sans référence). */
function trouverOnglet(ref, nom) {
  const parRef = ref != null && onglets.find((o) => o.ref === ref);
  if (parRef) return parRef;
  const parNom = onglets.filter((o) => o.ref == null && o.nom === nom);
  return parNom.length === 1 ? parNom[0] : null;
}

function contenu(o = actif) { return etatDe(o).doc.toString(); }

function estModifie(o = actif) { return !etatDe(o).doc.eq(o.docEnregistre); }

/** Onglet « sans titre » encore vide : un fichier ouvert peut prendre sa place. */
function estVierge(o) { return !o.ref && !o.aUnFichier && etatDe(o).doc.length === 0; }

function activerOnglet(o) {
  if (o !== actif) {
    if (actif) {
      actif.etat = vue.state;
      actif.defilement = vue.scrollDOM.scrollTop;
    }
    actif = o;
    vue.setState(o.etat);
    majHistorique();
    vue.scrollDOM.scrollTop = o.defilement;
    majOnglets();
    majModification();
  }
  if (!dialogueOuvert) vue.focus();
}

function changerOnglet(sens) {
  const i = onglets.indexOf(actif);
  activerOnglet(onglets[(i + sens + onglets.length) % onglets.length]);
}

async function fermerOnglet(o = actif) {
  if (estModifie(o)) {
    activerOnglet(o);
    if (!(await confirmerAbandon(o))) return false;
  }
  const i = onglets.indexOf(o);
  if (i < 0) return true;
  onglets.splice(i, 1);
  if (ongletExecute === o) ongletExecute = null;
  if (!onglets.length) creerOnglet();
  if (o === actif) {
    actif = null;
    activerOnglet(onglets[Math.min(i, onglets.length - 1)]);
  } else {
    majOnglets();
    majModification();
  }
  return true;
}

function majOnglets() {
  const barre = $("#onglets");
  barre.textContent = "";
  $(".nom-fichier-editeur").textContent = actif ? actif.nom : "";
  for (const o of onglets) {
    const modifie = estModifie(o);
    const el = creer("div", "onglet" + (o === actif ? " actif" : "") + (modifie ? " modifie" : "")
      + (o.confirme && !modifie ? " enregistre" : ""));
    el.setAttribute("role", "tab");
    el.setAttribute("aria-selected", o === actif);
    el.dataset.aide = o.erreur ? o.nom + " : contient une erreur" : o.nom;
    const nom = creer("span", "nom-onglet", o.nom);
    // Colonne : deux fichiers du même nom se distinguent par leur dossier, en gris.
    const dossier = colonneFichiers() && onglets.some((x) => x !== o && x.nom === o.nom) ? dossierParent(o.ref) : "";
    if (dossier) nom.appendChild(creer("span", "dossier-onglet", dossier));
    const fermer = creer("button", "fermer-onglet");
    fermer.tabIndex = -1;
    fermer.setAttribute("aria-label", `Fermer « ${o.nom} »`);
    fermer.dataset.aide = "Fermer l'onglet";
    fermer.dataset.raccourci = "W";
    fermer.innerHTML = icone("fermer");
    el.append(nom, fermer);
    el.addEventListener("mousedown", (e) => {
      if (e.button === 0 && !e.target.closest(".fermer-onglet")) { e.preventDefault(); activerOnglet(o); }
    });
    el.addEventListener("auxclick", (e) => { if (e.button === 1) fermerOnglet(o); }); // clic molette
    fermer.onclick = () => fermerOnglet(o);
    barre.appendChild(el);
  }
  const plus = creer("button", "nouvel-onglet");
  plus.tabIndex = -1;
  plus.setAttribute("aria-label", "Nouveau fichier");
  plus.dataset.aide = "Nouveau fichier";
  plus.dataset.raccourci = "N";
  plus.innerHTML = icone("plus");
  plus.onclick = nouveau;
  barre.appendChild(plus);
  const elActif = $(".onglet.actif", barre);
  if (elActif) elActif.scrollIntoView({ block: "nearest", inline: "nearest" });
}

/* État du fichier, dans son onglet (ou sa ligne de la colonne), à la place de la croix :
 *   point orange : modifié depuis le dernier enregistrement (le bouton Enregistrer est
 *                  aussi en orange) ;
 *   coche verte  : confirmation, pendant 2 secondes après un enregistrement. */
let signalPrecedent = "";

function majModification() {
  const modifie = estModifie();
  if (modifie && actif.confirme) finirConfirmation(actif);
  $("#groupe-enregistrer").classList.toggle("a-enregistrer", modifie);
  majChemin();
  const el = $("#onglets .onglet.actif");
  if (el) el.classList.toggle("modifie", modifie);
  // Python a besoin de savoir s'il faut poser une question à la fermeture de la fenêtre.
  const quelconque = onglets.some((o) => estModifie(o));
  const titre = actif.nom + (modifie ? " (modifié)" : "");
  const signal = quelconque + "|" + titre;
  if (signal !== signalPrecedent) {
    signalPrecedent = signal;
    api.signaler_modification(quelconque, titre);
  }
}

function confirmerEnregistrement(o) {
  clearTimeout(o.confirme);
  o.confirme = setTimeout(() => finirConfirmation(o), 2000);
  majOnglets();
}
function finirConfirmation(o) {
  clearTimeout(o.confirme);
  o.confirme = null;
  const el = $("#onglets").children[onglets.indexOf(o)];
  if (el) el.classList.remove("enregistre");
}

function marquerEnregistre(o, r) {
  o.aUnFichier = true;
  if (r.nom) o.nom = r.nom;
  if (r.ref !== undefined) o.ref = r.ref;
  o.docEnregistre = etatDe(o).doc;
  majOnglets();
  majModification();
}

/** Souligne la ligne de l'erreur dans l'onglet concerné (affiché ou non). */
function afficherErreurEditeur(info, o = actif) {
  const etat = etatDe(o);
  const n = Math.min(Math.max(1, info.ligne), etat.doc.lines);
  const ligne = etat.doc.line(n);
  const debut = ligne.from + (ligne.text.length - ligne.text.trimStart().length);
  const message = info.explication + (info.conseil ? "\n\n" + info.conseil : "");
  const effets = [marquerErreur.of(n)];
  if (o === actif) effets.push(EditorView.scrollIntoView(ligne.from, { y: "center" }));
  modifierOnglet(o, setDiagnostics(etat, [{ from: debut, to: Math.max(debut, ligne.to), severity: "error", message }]),
                 { effects: effets });
  o.erreur = true;
  majOnglets();
}

function effacerErreurEditeur(o = actif) {
  if (!o.erreur) return;
  o.erreur = false;
  modifierOnglet(o, setDiagnostics(etatDe(o), []), { effects: marquerErreur.of(null) });
  majOnglets();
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
  // Un flot continu (print dans une boucle) reste dans un seul bloc : on en coupe le début.
  if (caracteresConsole > MAX_CARACTERES_CONSOLE && sortie.firstChild === blocTexte) {
    const garde = blocTexte.textContent.slice(-Math.floor(MAX_CARACTERES_CONSOLE * 0.8));
    blocTexte.textContent = garde;
    caracteresConsole = garde.length;
  }
  if (enBas) defilerEnBas();
}

function ligneInfo(texte, classe = "") {
  const d = creer("div", "ligne-info " + classe, texte);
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

// Carte d'erreur, en trois parties : où (ligne et code, en gris), quoi (l'erreur, en rouge),
// que faire (le conseil, en vert, replié au départ pour que l'élève cherche d'abord seul).
function carteErreur(info) {
  const carte = creer("div", "carte-erreur");
  const fichierAutre = info.fichierCourant || !info.ligne ? ""
    : ` du fichier « ${(info.onglet && info.onglet.nom) || info.nomFichier || ""} »`;
  const allerALErreur = info.onglet && info.ligne ? () => {
    if (!onglets.includes(info.onglet)) return notifier("Ce fichier n'est plus ouvert.", "erreur");
    activerOnglet(info.onglet);
    allerALigne(info.ligne);
  } : null;
  const rendreCliquable = (el) => {
    if (!allerALErreur) return;
    el.classList.add("cliquable");
    el.dataset.aide = "Aller à cette ligne";
    el.onclick = allerALErreur;
  };
  const etape = (classe, nomIcone, ...contenu) => {
    const e = creer("div", "etape " + classe);
    const pastille = creer("span", "pastille");
    pastille.innerHTML = icone(nomIcone);
    const corps = creer("div", "corps");
    corps.append(...contenu.filter(Boolean));
    e.append(pastille, corps);
    carte.appendChild(e);
  };

  // Où : « LIGNE N — dans la fonction f() », puis la ligne de code, l'endroit exact souligné.
  if (info.ligne) {
    const titre = creer("div", "etiquette");
    const lien = creer(allerALErreur ? "button" : "span", "lien", `Ligne ${info.ligne}${fichierAutre}`);
    rendreCliquable(lien);
    titre.append(lien);
    if (info.fonction) titre.append(creer("span", "contexte", ` — dans la fonction ${info.fonction}()`));
    let blocCode = null;
    const code = info.code || "";
    if (code.trim()) {
      const indentation = code.length - code.trimStart().length;
      // Partie à souligner : les colonnes données par Python, sinon toute la ligne.
      let [debut, fin] = info.colonnes || [];
      if (!(debut >= 0 && fin > debut && debut < code.length)) [debut, fin] = [indentation, code.length];
      debut = Math.max(debut, indentation);
      fin = Math.min(fin, code.length);
      blocCode = creer("div", "code");
      blocCode.append(code.slice(indentation, debut), creer("span", "souligne", code.slice(debut, fin)), code.slice(fin));
      rendreCliquable(blocCode);
    }
    etape("ou", "repere", titre, blocCode);
  }

  // Quoi : « ERREUR DE TYPE (TypeError) », l'explication, et le message Python d'origine à la demande.
  const ligneTitre = creer("div", "ligne-titre");
  ligneTitre.append(creer("strong", "titre", info.categorie || "Erreur"));
  const nomType = info.type || (info.original || "").split(":")[0].trim();
  if (/^[A-Za-z_][\w.]*$/.test(nomType)) {
    const nomPython = creer("span", "nom-python");
    nomPython.append("(", creer("code", "type-erreur", nomType), ")");
    ligneTitre.append(nomPython);
  }
  const explication = creer("p", "explication");
  avecCode(explication, info.explication || "");
  let original = null;
  if (info.original) {
    original = creer("code", "message-original", info.original);
    original.hidden = true;
    const voir = creer("button", "bouton-icone petit voir-original");
    voir.innerHTML = icone("terminal");
    voir.dataset.aide = "Message Python d'origine";
    voir.setAttribute("aria-label", "Message Python d'origine");
    voir.setAttribute("aria-expanded", "false");
    voir.onclick = () => {
      original.hidden = !original.hidden;
      voir.setAttribute("aria-expanded", String(!original.hidden));
    };
    ligneTitre.append(voir);
  }
  etape("quoi", "alerte", ligneTitre, explication, original);

  // Que faire : le conseil, caché au départ ; « CONSEIL › » l'ouvre.
  if (info.conseil) {
    const texte = creer("span", "texte-conseil");
    avecCode(texte, info.conseil);
    texte.hidden = true;
    const titre = creer("button", "etiquette ouvrir-conseil", "Conseil");
    titre.insertAdjacentHTML("beforeend", icone("chevron"));
    titre.setAttribute("aria-expanded", "false");
    titre.onclick = () => {
      texte.hidden = !texte.hidden;
      titre.setAttribute("aria-expanded", String(!texte.hidden));
    };
    etape("conseil", "conseil", titre, texte);
  }
  blocTexte = null;
  insererDansConsole(carte);
  defilerEnBas();
}

function afficherSaisie() {
  const ligne = creer("span", "ligne-saisie");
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
  const champ = creer("span", "champ-saisie");
  const curseur = creer("span", "curseur-saisie");
  curseur.setAttribute("aria-hidden", "true");
  champ.append(saisie, curseur);
  const champTexte = saisie;  // « saisie » repasse à null quand la ligne est retirée
  const placer = () => placerCurseur(champTexte, curseur);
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
  const largeur = mesureTexte.measureText(champ.value + "MM").width;
  champ.parentElement.style.width = Math.ceil(largeur) + "px";
  const debut = champ.selectionStart ?? champ.value.length;
  const x = mesureTexte.measureText(champ.value.slice(0, debut)).width - champ.scrollLeft;
  curseur.style.transform = `translateX(${Math.max(0, Math.min(x, champ.clientWidth - 4))}px)`;
  curseur.classList.toggle("cache", champ.selectionStart !== champ.selectionEnd);
  // Écran tactile : le champ n'a pas le focus (sinon le clavier cacherait la console),
  // mais le curseur clignote quand même pour montrer que le programme attend une réponse.
  curseur.classList.toggle("actif", document.activeElement === champ || ecranTactile());
  // Relance le clignotement : le curseur reste allumé pendant qu'on tape.
  curseur.style.animation = "none";
  void curseur.offsetWidth;
  curseur.style.animation = "";
}

function retirerSaisie() {
  if (saisie && saisie.closest(".ligne-saisie")) saisie.closest(".ligne-saisie").remove();
  saisie = null;
  // Un champ retiré de la page ne signale pas toujours qu'il perd le focus.
  if (document.body.classList.contains("clavier-ouvert")) setTimeout(ajusterAuClavier);
}

sortie.addEventListener("mouseup", () => {
  if (saisie && !window.getSelection().toString()) saisie.focus();
});

$("#btn-effacer").onclick = () => {
  const avaitSaisie = !!saisie;
  viderConsole();
  if (!enCours) definirEtat(null);  // « Erreur », « Terminé »… ne concernent plus rien d'affiché
  if (avaitSaisie) { afficherSaisie(); if (!ecranTactile()) saisie.focus(); }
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
async function confirmerAbandon(o = actif) {
  if (!estModifie(o)) return true;
  const choix = await demander(
    "Enregistrer les modifications ?",
    `Le fichier « ${o.nom} » contient des modifications qui ne sont pas enregistrées.`,
    [
      { cle: null, texte: "Annuler", style: "lien" },
      { cle: "abandonner", texte: "Ne pas enregistrer" },
      { cle: "enregistrer", texte: "Enregistrer", style: "principal" },
    ],
  );
  if (choix === "enregistrer") return await enregistrer(false, o);
  return choix === "abandonner";
}

function nouveau() {
  activerOnglet(creerOnglet());
}

async function ouvrir() {
  afficherFichierOuvert(await api.ouvrir(actif.ref));
}

async function ouvrirRecent(ref) {
  afficherFichierOuvert(await api.ouvrir_recent(ref));
}

async function menuRecents() {
  const recents = await api.fichiers_recents();
  const elements = recents.map((f) => ({ texte: f.nom, detail: f.dossier, action: () => ouvrirRecent(f.ref) }));
  if (!elements.length) elements.push({ texte: "Aucun fichier récent", inactif: true });
  elements.push("-", { texte: "Ouvrir un autre fichier…", raccourci: "O", discret: true, action: ouvrir });
  ouvrirMenu($("#btn-recents"), elements);
}

function menuEnregistrer() {
  ouvrirMenu($("#btn-plus-enregistrer"), [
    { texte: "Enregistrer sous…", icone: "enregistrer-sous", raccourci: "Maj+S", action: () => enregistrer(true) },
  ]);
}

/* ------------------------------------------------------------------ *
 * Menus des petites flèches (Ouvrir ▾, Enregistrer ▾)                 *
 * ------------------------------------------------------------------ */
let menuOuvert = null;

function fermerMenu() {
  if (!menuOuvert) return;
  menuOuvert.ancre.classList.remove("ouverte");
  menuOuvert.remove();
  menuOuvert = null;
}

function ouvrirMenu(ancre, elements) {
  const memeMenu = menuOuvert && menuOuvert.ancre === ancre;
  fermerMenu();
  if (memeMenu) return;  // second clic sur la flèche : on referme
  const menu = document.createElement("div");
  menu.className = "menu-deroulant";
  menu.setAttribute("role", "menu");
  menu.ancre = ancre;
  for (const e of elements) {
    if (e === "-") {
      menu.appendChild(creer("div", "menu-separateur"));
      continue;
    }
    const b = creer("button", "menu-element" + (e.discret ? " discret" : ""));
    b.setAttribute("role", "menuitem");
    b.disabled = !!e.inactif;
    if (e.icone) b.insertAdjacentHTML("beforeend", icone(e.icone));
    // Texte seulement (jamais innerHTML) : les noms de fichiers viennent du disque.
    const texte = creer("span", "menu-texte", e.texte);
    if (e.detail) texte.appendChild(creer("small", "", e.detail));
    b.appendChild(texte);
    if (e.raccourci) b.appendChild(creer("kbd", "", texteRaccourci(e.raccourci)));
    if (e.action) b.onclick = () => { fermerMenu(); e.action(); };
    menu.appendChild(b);
  }
  document.body.appendChild(menu);
  ancre.classList.add("ouverte");
  const zone = ancre.closest(".bouton-double").getBoundingClientRect();
  menu.style.left = Math.max(8, Math.min(zone.left, window.innerWidth - menu.offsetWidth - 8)) + "px";
  menu.style.top = zone.bottom + 4 + "px";
  menuOuvert = menu;
  const premier = menu.querySelector("button:not(:disabled)");
  if (premier) premier.focus();
}

document.addEventListener("mousedown", (e) => {
  if (menuOuvert && !menuOuvert.contains(e.target) && !menuOuvert.ancre.contains(e.target)) fermerMenu();
});
document.addEventListener("keydown", (e) => {
  if (!menuOuvert) return;
  if (e.key === "Escape") {
    e.preventDefault();
    e.stopPropagation();
    const ancre = menuOuvert.ancre;
    fermerMenu();
    ancre.focus();
  } else if (e.key === "ArrowDown" || e.key === "ArrowUp") {
    e.preventDefault();
    const boutons = [...menuOuvert.querySelectorAll("button:not(:disabled)")];
    const i = boutons.indexOf(document.activeElement);
    const j = e.key === "ArrowDown" ? (i + 1) % boutons.length : (i - 1 + boutons.length) % boutons.length;
    boutons[j].focus();
  }
}, true);
window.addEventListener("resize", fermerMenu);
window.addEventListener("blur", fermerMenu);

/* Fichiers ouverts depuis le système (glissés sur la fenêtre, double-clic dans le Finder…). */
function ouvrirFichiers(liste) {
  for (const r of liste) afficherFichierOuvert(r);
}

function afficherFichierOuvert(r) {
  if (!r) return;
  if (r.erreur) return notifier(r.erreur, "erreur");
  // Déjà ouvert : on y va simplement.
  const deja = r.ref != null && onglets.find((o) => o.ref === r.ref);
  if (deja) return activerOnglet(deja);
  const remplace = estVierge(actif) ? actif : null;
  const o = creerOnglet({ nom: r.nom, contenu: r.contenu, ref: r.ref });
  if (remplace) {
    onglets.splice(onglets.indexOf(o), 1);
    onglets.splice(onglets.indexOf(remplace), 1, o);
    actif = null;
  }
  activerOnglet(o);
}

async function enregistrer(sous = false, o = actif) {
  const texte = contenu(o);
  const r = sous ? await api.enregistrer_sous(o.ref, texte) : await api.enregistrer(o.ref, texte);
  if (!r) return false;
  if (r.erreur) { notifier(r.erreur, "erreur"); return false; }
  // « Enregistrer sous » par-dessus un fichier ouvert dans un autre onglet :
  // cet autre onglet n'est plus à jour.
  const autre = r.ref != null && onglets.find((x) => x !== o && x.ref === r.ref);
  if (autre) {
    if (!estModifie(autre)) { onglets.splice(onglets.indexOf(autre), 1); if (ongletExecute === autre) ongletExecute = null; }
    else { autre.ref = null; autre.aUnFichier = false; }
  }
  marquerEnregistre(o, r);
  // Version web sans accès aux fichiers (Firefox, Safari) : un simple téléchargement, dont
  // on ne voit pas la fin. Pas de coche verte, elle arriverait avant la fenêtre du navigateur.
  if (!r.telecharge) confirmerEnregistrement(o);
  return true;
}

/* Écran tactile (tablette, téléphone) : donner le focus à un champ ouvre le clavier.
   Il ne doit s'ouvrir que si l'élève touche lui-même un champ. */
const ecranTactile = () => matchMedia("(pointer: coarse)").matches;

/* Écran tactile : quand le clavier s'ouvre pour répondre à input(), il recouvrirait la console.
   La page se réduit alors à la partie visible au-dessus du clavier, la console prend presque
   toute la place et défile jusqu'à la ligne de réponse. Tout revient quand le clavier se ferme.

   À la fermeture (dernière réponse, toucher ailleurs), l'éditeur ne revient qu'une fois le clavier
   rentré : sinon il réapparaît tassé au-dessus du clavier, puis la page saute une deuxième fois
   quand le clavier disparaît. En attendant, la console suit le clavier qui descend. */
let hauteurSansClavier = 0;    // hauteur visible quand le clavier est fermé
let attenteClavier = null;     // délai de secours si le navigateur ne signale pas la fermeture

function ajusterAuClavier() {
  const vv = window.visualViewport;
  const ouvert = ecranTactile() && !!saisie && document.activeElement === saisie;
  const affiche = document.body.classList.contains("clavier-ouvert");
  if (!affiche && !ouvert) {
    if (vv) hauteurSansClavier = vv.height;
    return;
  }
  const clavierVisible = vv && vv.height < hauteurSansClavier - 80;
  if (affiche && !ouvert && clavierVisible) {
    document.documentElement.style.height = vv.height + "px";
    if (!attenteClavier) attenteClavier = setTimeout(() => { attenteClavier = null; retablirApresClavier(); }, 700);
    return;
  }
  if (!ouvert) return retablirApresClavier();
  clearTimeout(attenteClavier);
  attenteClavier = null;
  if (!affiche) {
    // La console s'agrandit en douceur jusqu'à toute la page ; l'éditeur, encore là pendant
    // ce temps, se réduit au-dessus, puis disparaît.
    const depart = tailleConsole();
    document.body.classList.add("clavier-ouvert", "ouverture-clavier");
    animerConsole(depart, "100%", () => document.body.classList.remove("ouverture-clavier"));
  }
  document.documentElement.style.height = vv ? vv.height + "px" : "";
  window.scrollTo(0, 0);  // iOS fait défiler la page sous le clavier au lieu de la réduire
  saisie.scrollIntoView({ block: "nearest" });
}

function retablirApresClavier() {
  clearTimeout(attenteClavier);
  attenteClavier = null;
  if (!document.body.classList.contains("clavier-ouvert")) return;
  document.documentElement.style.height = "";
  // La console reprend sa taille en douceur (de toute la page à sa part habituelle),
  // pendant que l'éditeur et la barre d'état reviennent en fondu.
  document.body.classList.remove("ouverture-clavier");
  const depart = tailleConsole();
  document.body.classList.remove("clavier-ouvert");
  const arrivee = tailleConsole();
  document.body.classList.add("retour-clavier");
  animerConsole(depart, arrivee + "px", () => document.body.classList.remove("retour-clavier"));
}

/* Taille de la console dans le sens où elle partage la place avec l'éditeur. */
function tailleConsole() {
  const c = $("#zone-console");
  const r = c.getBoundingClientRect();
  return getComputedStyle(c.parentElement).flexDirection.startsWith("row") ? r.width : r.height;
}

/* Fait passer la console de depart (px) à arrivee (« 100% » ou « 250px ») en 0,5 s. */
let finAnimationConsole = null;
function animerConsole(depart, arrivee, apres) {
  const c = $("#zone-console");
  clearTimeout(finAnimationConsole);
  c.style.transition = "none";
  c.style.flex = `0 0 ${depart}px`;
  void c.offsetWidth;
  c.style.transition = "flex-basis 0.5s cubic-bezier(0.2, 0.8, 0.2, 1)";
  c.style.flexBasis = arrivee;
  defilerEnBas();
  finAnimationConsole = setTimeout(() => {
    c.style.transition = c.style.flex = "";
    apres();
    defilerEnBas();
    if (saisie && document.activeElement === saisie) saisie.scrollIntoView({ block: "nearest" });
  }, 550);
}
if (window.visualViewport) {
  hauteurSansClavier = window.visualViewport.height;
  window.visualViewport.addEventListener("resize", ajusterAuClavier);
}
document.addEventListener("focusin", ajusterAuClavier);
document.addEventListener("focusout", () => setTimeout(ajusterAuClavier));  // après le changement de focus

async function executer() {
  if (dialogueOuvert) return;
  if (pleinEcran === "editeur") basculerPleinEcran(null); // pour voir ce qu'affiche le programme
  // Le clavier cache la console : on le ferme pour voir le résultat.
  if (ecranTactile() && document.activeElement) document.activeElement.blur();
  if (enCours) await arreter();
  if (vue.state.doc.length === 0) return notifier("Le programme est vide : écris d'abord du code.", "erreur");
  for (const o of onglets) effacerErreurEditeur(o);
  viderConsole();
  const o = actif;
  const r = await api.executer(o.ref, contenu(o), o.nom);
  if (r.erreur) return notifier(r.erreur, "erreur");
  if (r.enregistre) marquerEnregistre(o, { nom: r.nom });
  ongletExecute = o;
  enCours = true;
  $("#btn-executer").hidden = true;
  $("#btn-arreter").hidden = false;
  definirEtat("en-cours", "En cours");
  ligneInfo("Exécution de " + r.nom);
  afficherSaisie();
  if (!ecranTactile()) saisie.focus({ preventScroll: true });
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
  if (!ecranTactile() && (document.activeElement === document.body || !document.activeElement)) vue.focus();
}

/* Appelée par Python avec la sortie du programme. */
function recevoir(evenements) {
  for (const [genre, valeur] of evenements) {
    if (genre === "texte") ecrireTexte(valeur);
    else if (genre === "erreur") {
      // L'onglet où se trouve l'erreur : le programme exécuté, ou un autre fichier ouvert (module importé).
      const cible = valeur.fichierCourant ? ongletExecute : trouverOnglet(valeur.refFichier, valeur.nomFichier);
      valeur.onglet = cible && onglets.includes(cible) && valeur.ligne ? cible : null;
      carteErreur(valeur);
      if (valeur.onglet) afficherErreurEditeur(valeur, valeur.onglet);
    } else if (genre === "fichiers") remplacerContenus(valeur);
    else if (genre === "fin") finExecution(valeur);
  }
  return true;
}

/* Version web : fichiers que le programme a modifiés ou créés (open("donnees.txt", "w")).
   - Fichier ouvert dans un onglet : l'onglet prend le nouveau contenu, comme une
     modification faite au clavier (point orange, Ctrl/Cmd + Z revient en arrière).
   - Fichier sans onglet : un onglet s'ouvre à côté, pas encore enregistré (point orange),
     sans quitter le programme affiché. */
function remplacerContenus(fichiers) {
  for (const f of fichiers) {
    const o = trouverOnglet(f.ref, f.nom);
    if (!o) {
      const nouveau = creerOnglet({ nom: f.nom, contenu: f.contenu });
      nouveau.docEnregistre = EditorState.create({ doc: "" }).doc;
      continue;
    }
    if (contenu(o) !== f.contenu) modifierOnglet(o, { changes: { from: 0, to: etatDe(o).doc.length, insert: f.contenu } });
  }
  majOnglets();
  majModification();
}

/* Appelée par Python quand on ferme la fenêtre avec des modifications non enregistrées. */
async function demanderFermeture() {
  if (dialogueOuvert) return;
  for (const o of onglets.filter((x) => estModifie(x))) {
    activerOnglet(o);
    if (!(await confirmerAbandon(o))) return;
  }
  api.quitter();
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
  majDispositionFichiers();
  document.querySelectorAll("#choix-theme button").forEach((b) => {
    b.classList.toggle("actif", b.dataset.valeur === r.theme);
    b.setAttribute("aria-checked", b.dataset.valeur === r.theme);
  });
  if (vue && tailleMesuree !== null && tailleMesuree !== r.taille_police)
    vue.dispatch({ effects: compartimentTaille.reconfigure(EditorView.theme({})) });
  tailleMesuree = r.taille_police;
  if (vue) vue.requestMeasure();
}

/* Bouton à bascule : son icône et son aide montrent ce qu'un clic va faire (cible). */
function majBoutonBascule(bouton, cible, aide, nomIcone) {
  if (bouton.dataset.cible === cible) return;
  bouton.dataset.cible = cible;
  bouton.dataset.aide = aide;
  bouton.setAttribute("aria-label", aide);
  bouton.dataset.icone = nomIcone;
  bouton.innerHTML = icone(nomIcone);
}

/* Bouton de position de la console (à côté du plein écran) : il montre où la console va aller. */
function majBoutonConsole() {
  const cible = reglages.position_console === "droite" ? "bas" : "droite";
  majBoutonBascule($("#btn-position-console"), cible,
                   cible === "droite" ? "Mettre la console à droite" : "Mettre la console en bas", "console-" + cible);
}
document.querySelectorAll("#choix-theme button").forEach((b) =>
  (b.onclick = () => changerReglages({ theme: b.dataset.valeur })));

/* Fichiers ouverts en onglets (en haut de l'éditeur) ou en colonne (à gauche). Les mêmes
   éléments servent aux deux : #onglets est simplement déplacé dans la colonne. Écran très
   étroit (téléphone) : toujours en onglets. Plein écran de l'éditeur : colonne masquée. */
const ecranEtroit = window.matchMedia("(max-width: 500px)");
function colonneFichiers() { return document.body.classList.contains("fichiers-colonne"); }
function majDispositionFichiers() {
  const colonne = reglages.disposition_fichiers === "colonne" && !ecranEtroit.matches;
  const col = $("#colonne-fichiers");
  col.style.width = reglages.largeur_fichiers + "px";
  const bouton = $("#btn-disposition-fichiers");
  bouton.hidden = ecranEtroit.matches;
  const cible = colonne ? "onglets" : "colonne";
  majBoutonBascule(bouton, cible, "Afficher les fichiers en " + cible, "fichiers-" + cible);
  if (colonne === colonneFichiers()) return;
  document.body.classList.toggle("fichiers-colonne", colonne);
  col.hidden = !colonne;
  $("#separateur-fichiers").hidden = !colonne;
  if (colonne) {
    col.appendChild($("#onglets"));
    $(".entete-fichiers").appendChild(bouton);
  } else {
    $(".barre-onglets").prepend($("#onglets"));
    $("#btn-plein-ecran-editeur").before(bouton);
  }
  $(".nom-fichier-editeur").hidden = !colonne;
  $("#onglets").setAttribute("aria-orientation", colonne ? "vertical" : "horizontal");
  if (actif) majOnglets();
  if (vue) vue.requestMeasure();
}
ecranEtroit.addEventListener("change", () => { if (reglages.disposition_fichiers) majDispositionFichiers(); });
$("#btn-disposition-fichiers").onclick = () =>
  changerReglages({ disposition_fichiers: colonneFichiers() ? "onglets" : "colonne" });
/** Nom du dossier qui contient le fichier (chemin de la version de bureau), ou "". */
function dossierParent(ref) {
  if (typeof ref !== "string") return "";
  const morceaux = ref.split(/[\\/]/);
  return morceaux.length > 1 ? morceaux[morceaux.length - 2] : "";
}
$("#btn-position-console").onclick = () =>
  changerReglages({ position_console: reglages.position_console === "droite" ? "bas" : "droite" });

/* Console ou éditeur en plein écran : tout le reste est masqué, la fenêtre (ou le navigateur)
   passe en plein écran. Échap ou le bouton « Échap pour sortir » ramène l'affichage habituel.
   Pas mémorisé. */
let pleinEcran = null; // "console", "editeur" ou null
let minuteurAideSortie = null;
function basculerPleinEcran(zone) {
  if (zone === pleinEcran) return;
  const avant = pleinEcran;
  pleinEcran = zone;
  document.body.classList.toggle("console-plein-ecran", zone === "console");
  document.body.classList.toggle("editeur-plein-ecran", zone === "editeur");
  const sortir = $("#sortir-plein-ecran");
  sortir.hidden = !zone;
  sortir.classList.remove("estompe");
  clearTimeout(minuteurAideSortie);
  if (zone) {
    if (ecranTactile()) sortir.textContent = "Quitter le plein écran";
    // Place laissée à droite des lignes d'information de la console : largeur du bouton
    // + 12 px d'écart, moins la marge de la console (18 px) déjà présente à droite du texte.
    document.body.style.setProperty("--place-sortir", (sortir.offsetWidth + 12 + 12 - 18) + "px");
    minuteurAideSortie = setTimeout(() => sortir.classList.add("estompe"), 3000);
  }
  if (!avant !== !zone) {
    if (api && api.plein_ecran) api.plein_ecran(!!zone);
    else pleinEcranNavigateur(!!zone);
  }
  if (vue) {
    vue.requestMeasure();
    if (zone === "editeur" && !ecranTactile()) vue.focus();
  }
}
function pleinEcranNavigateur(actif) {
  const page = document.documentElement;
  const enCours = document.fullscreenElement || document.webkitFullscreenElement;
  try {
    if (actif && !enCours) {
      const p = (page.requestFullscreen || page.webkitRequestFullscreen || (() => null)).call(page);
      if (p && p.catch) p.catch(() => {});
    } else if (!actif && enCours) {
      const p = (document.exitFullscreen || document.webkitExitFullscreen).call(document);
      if (p && p.catch) p.catch(() => {});
    }
  } catch (e) { /* plein écran refusé : la zone occupe quand même toute la page */ }
}
// Dans le navigateur, Échap quitte le plein écran sans que la page reçoive la touche.
for (const ev of ["fullscreenchange", "webkitfullscreenchange"]) {
  document.addEventListener(ev, () => {
    if (pleinEcran && !(document.fullscreenElement || document.webkitFullscreenElement)
        && !(api && api.plein_ecran)) basculerPleinEcran(null);
  });
}
$("#btn-plein-ecran").onclick = () => basculerPleinEcran("console");
$("#btn-plein-ecran-editeur").onclick = () => basculerPleinEcran("editeur");
$("#sortir-plein-ecran").onclick = () => basculerPleinEcran(null);
// Version web sur téléphone : pas de plein écran (boutons masqués, voir style.css). Si on y était
// déjà (tablette tournée, fenêtre réduite), on en sort.
const ecranTelephone = window.matchMedia("(max-width: 500px), (pointer: coarse) and (max-height: 500px)");
ecranTelephone.addEventListener("change", () => {
  if (ecranTelephone.matches && pleinEcran && document.body.classList.contains("version-web")) basculerPleinEcran(null);
});

/* Bornes des réglages : données par Python (parametres.py), la seule source. */
let LIMITES = null;  // { taille_police: [min, max], ... }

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

/* Enregistrés par Python un instant après (le curseur de zoom en envoie beaucoup d'affilée).
   Les changements s'additionnent : un thème choisi juste avant un zoom n'est pas perdu. */
let minuteurReglages = null, reglagesAEnvoyer = {};
function changerReglages(changements, { appliquer = true } = {}) {
  Object.assign(reglages, changements);
  Object.assign(reglagesAEnvoyer, changements);
  if (appliquer) appliquerReglages();
  clearTimeout(minuteurReglages);
  minuteurReglages = setTimeout(() => {
    const envoi = reglagesAEnvoyer;
    reglagesAEnvoyer = {};
    api.changer_reglages(envoi);
  }, 250);
}

function changerTaille(delta) {
  const taille = delta === null ? TAILLE_NORMALE : borner(reglages.taille_police + delta, LIMITES.taille_police);
  changerReglages({ taille_police: taille });
}

/* Séparateurs à faire glisser. debut(e) est appelée à l'appui et renvoie
   { horizontal, bouger(ev), finir() } pour ce glissement. */
function separateur(sep, debut) {
  sep.addEventListener("pointerdown", (e) => {
    e.preventDefault();
    sep.setPointerCapture(e.pointerId);
    sep.classList.add("glisse");
    const g = debut(e);
    document.body.classList.add("redimensionne");
    document.body.classList.toggle("horizontal", g.horizontal);
    sep.addEventListener("pointermove", g.bouger);
    sep.addEventListener("pointerup", () => {
      sep.classList.remove("glisse");
      document.body.classList.remove("redimensionne", "horizontal");
      sep.removeEventListener("pointermove", g.bouger);
      g.finir();
      if (vue) vue.requestMeasure();
    }, { once: true });
  });
}
const borner = (valeur, [min, max]) => Math.max(min, Math.min(max, valeur));

/* Taille de la console. */
separateur($("#separateur"), () => {
  const droite = reglages.position_console === "droite";
  const zone = $("#espace-travail").getBoundingClientRect();
  return {
    horizontal: droite,
    bouger: (ev) => {
      const p = droite ? (zone.right - ev.clientX) / zone.width : (zone.bottom - ev.clientY) / zone.height;
      reglages.proportion_console = borner(p, LIMITES.proportion_console);
      appliquerReglages();
    },
    finir: () => changerReglages({ proportion_console: reglages.proportion_console }, { appliquer: false }),
  };
});

/* Largeur de la colonne des fichiers. */
separateur($("#separateur-fichiers"), () => {
  const zone = $("#zone-editeur").getBoundingClientRect();
  const [min, max] = LIMITES.largeur_fichiers;
  return {
    horizontal: true,
    bouger: (ev) => {
      reglages.largeur_fichiers = Math.round(borner(ev.clientX - zone.left, [min, Math.min(max, zone.width * 0.6)]));
      $("#colonne-fichiers").style.width = reglages.largeur_fichiers + "px";
    },
    finir: () => changerReglages({ largeur_fichiers: reglages.largeur_fichiers }, { appliquer: false }),
  };
});

/* ------------------------------------------------------------------ *
 * Version : nouvelle version disponible, fenêtre « À propos »         *
 * ------------------------------------------------------------------ */
let infosMaj = null;  // {actuelle, derniere, plusRecente}

async function verifierMiseAJour() {
  try { infosMaj = await api.mise_a_jour(); } catch (e) { return; }
  const pastille = $("#badge-version .pastille-maj");
  pastille.hidden = !infosMaj.plusRecente;
  $("#badge-version").dataset.aide = infosMaj.plusRecente
    ? `Nouvelle version disponible : Squama ${infosMaj.derniere}`
    : `Squama ${infos.version} · Python ${infos.python}`;
}

function aPropos() {
  const d = creer("div", "dialogue a-propos");
  d.setAttribute("role", "dialog");
  d.setAttribute("aria-label", "À propos de Squama");
  // Titre : « Squama », dont le S est le logo.
  d.insertAdjacentHTML("beforeend", `<h2 class="nom-logo" aria-label="Squama"><span aria-hidden="true">quama</span></h2>
    <p class="version"></p>
    <p class="python"></p>
    <p class="description">Un éditeur Python simple, léger, avec les messages d'erreur en français,
      pour apprendre à programmer.</p>
    <button class="lien-site">squama.app</button>`);
  // Le serpent seul (sans le carré), recadré sur son tracé ; l'œil est un trou, comme sur l'icône.
  const serpent = $("#badge-version svg path").getAttribute("d");
  $(".nom-logo", d).insertAdjacentHTML("afterbegin", `<svg viewBox="7.8 6.6 15.7 19.8" aria-hidden="true">
    <mask id="oeil-a-propos" maskUnits="userSpaceOnUse" x="7" y="6" width="17" height="21">
      <rect x="7" y="6" width="17" height="21" fill="#fff"/><circle cx="20.293" cy="8.261" r="1.05" fill="#000"/></mask>
    <g transform="translate(.2 .8)" mask="url(#oeil-a-propos)"><path d="${serpent}"/></g></svg>`);
  $(".python", d).textContent = "Python " + infos.python;
  $(".lien-site", d).onclick = ouvrirPageProjet;
  const croix = creer("button", "fermer-a-propos");
  croix.dataset.icone = "fermer";
  croix.setAttribute("aria-label", "Fermer");
  croix.onclick = fermerDialogue;
  d.prepend(croix);
  majAPropos(d);
  ouvrirDialogue(d);
  d.tabIndex = -1;
  d.focus();  // pas un des liens : il s'afficherait comme sélectionné
}

function ouvrirTelechargement() {
  if (api.ouvrir_page_telechargement) api.ouvrir_page_telechargement();
  else window.open(infos.pageTelechargement, "_blank", "noopener");
}

function ouvrirPageProjet() {
  if (api.ouvrir_page_projet) api.ouvrir_page_projet();
  else window.open(infos.pageProjet, "_blank", "noopener");
}

/* Ligne de la version, et bouton « Télécharger » quand une nouvelle version existe.
   (La vérification se désactive dans le fichier de réglages : verifier_mises_a_jour.) */
function majAPropos(d) {
  const ligne = $(".version", d);
  ligne.textContent = "Version " + infos.version;
  const ancien = $(".telecharger", d);
  if (ancien) ancien.remove();
  if (infosMaj && infosMaj.plusRecente) {
    const b = creer("button", "telecharger", "Télécharger la " + infosMaj.derniere);
    b.dataset.icone = "mise-a-jour";
    b.onclick = () => { ouvrirTelechargement(); fermerDialogue(); };
    $(".python", d).after(b);  // sous Python : le numéro de Squama reste lié au sien
    placerIcones(d);
  } else if (infosMaj && infosMaj.derniere) {
    ligne.append(" · ", creer("span", "a-jour", "À jour"));
  }
}

/* Annuler / Refaire (écran tactile) : le bouton ne prend pas le focus, sinon le clavier
   de l'écran se fermerait à chaque appui. */
for (const [id, commande] of [["#btn-annuler", undo], ["#btn-refaire", redo]]) {
  $(id).addEventListener("pointerdown", (e) => e.preventDefault());
  $(id).addEventListener("mousedown", (e) => e.preventDefault());
  $(id).onclick = () => commande(vue);
}
// Rien à annuler (ou à refaire) : le bouton est grisé.
function majHistorique() {
  if (!vue) return;
  $("#btn-annuler").disabled = undoDepth(vue.state) === 0;
  $("#btn-refaire").disabled = redoDepth(vue.state) === 0;
}

/* Zoom à la molette et au trackpad : Ctrl + molette (Cmd + molette sur Mac) et pincement,
   comme Ctrl/Cmd + et −. Le navigateur (et WebView2) ne zoome alors pas toute la page.
   - Molette d'une souris : un cran = un pas (grands écarts, plusieurs crans = plusieurs pas).
   - Pincement dans Chrome, Edge, WebView2 et Firefox : arrive comme une molette avec Ctrl, en
     petits écarts, qu'on additionne.
   - Pincement dans Safari et l'app Mac (WebKit) : événements « gesture », avec un facteur d'échelle. */
(function () {
  let cumul = 0, minuteur = null, geste = null;
  window.addEventListener("wheel", (e) => {
    if (!(e.ctrlKey || e.metaKey)) return;
    e.preventDefault();
    if (geste) return; // pincement WebKit déjà traité par les événements « gesture »
    const d = e.deltaMode === 1 ? e.deltaY * 33 : e.deltaMode === 2 ? e.deltaY * 400 : e.deltaY;
    if (Math.abs(d) >= 50) { changerTaille(d > 0 ? -1 : +1); cumul = 0; return; }
    cumul += d;
    clearTimeout(minuteur);
    minuteur = setTimeout(() => (cumul = 0), 300);
    while (Math.abs(cumul) >= 8) { // environ 9 pas quand on double l'écart des doigts
      changerTaille(cumul > 0 ? -1 : +1);
      cumul -= Math.sign(cumul) * 8;
    }
  }, { passive: false });
  document.addEventListener("gesturestart", (e) => { e.preventDefault(); geste = reglages.taille_police; });
  document.addEventListener("gesturechange", (e) => {
    e.preventDefault();
    if (geste === null) return;
    const taille = borner(Math.round(geste * e.scale), LIMITES.taille_police);
    if (taille !== reglages.taille_police) changerReglages({ taille_police: taille });
  });
  document.addEventListener("gestureend", (e) => { e.preventDefault(); geste = null; });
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
  // Échap ferme d'abord l'autocomplétion ou la recherche de l'éditeur, s'il y en a une.
  else if (e.key === "Escape" && pleinEcran && !document.querySelector(".cm-tooltip-autocomplete, .cm-search"))
    action = () => basculerPleinEcran(null);
  else if (e.key === "F5" && e.shiftKey) action = arreter;
  else if (e.key === "F5" || (mod && e.key === "Enter")) action = executer;
  else if (mod && (k === "." || e.key === "F2")) action = arreter;
  else if (e.ctrlKey && e.key === "Tab") action = () => changerOnglet(e.shiftKey ? -1 : 1);
  else if (mod && e.altKey && (e.key === "ArrowRight" || e.key === "ArrowLeft"))
    action = () => changerOnglet(e.key === "ArrowRight" ? 1 : -1);
  else if (mod && !e.altKey && toucheZoom(e)) action = () => changerTaille(toucheZoom(e));
  else if (mod && !e.altKey) {
    action = {
      n: nouveau, o: ouvrir, s: () => enregistrer(e.shiftKey), w: () => fermerOnglet(), t: nouveau,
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
$("#btn-recents").onclick = menuRecents;
$("#btn-plus-enregistrer").onclick = menuEnregistrer;
$("#chemin-fichier").onclick = () => { if (actif.ref) api.montrer_dans_dossier(actif.ref); };
$("#btn-executer").onclick = executer;
$("#btn-arreter").onclick = arreter;
document.addEventListener("contextmenu", (e) => {
  if (!e.target.closest(".cm-content, #sortie, input")) e.preventDefault();
});

/* ------------------------------------------------------------------ *
 * Chemin du fichier (barre d'état)                                    *
 * ------------------------------------------------------------------ */
let cheminDisponible = false;
let cheminAffiche = "";

/* Trop long pour la place : on coupe au début, jamais le nom du fichier
   (« …/NSI/TP3/exercice2.py »). Le chemin complet est dans l'info-bulle. */
function majChemin(force = false) {
  const el = $("#chemin-fichier");
  el.hidden = !cheminDisponible;
  if (!cheminDisponible) return;
  const ref = actif.ref || "";
  const cle = ref + "|" + el.parentElement.clientWidth;
  if (cle === cheminAffiche && !force) return;
  cheminAffiche = cle;
  el.classList.toggle("sans-fichier", !ref);
  if (!ref) {
    el.textContent = "Pas encore enregistré";
    delete el.dataset.aide;
    return;
  }
  el.dataset.aide = "Ouvrir le dossier : " + ref;
  const sep = ref.includes("\\") ? "\\" : "/";
  const morceaux = ref.split(sep);
  el.textContent = ref;
  for (let i = 1; i < morceaux.length - 1 && el.scrollWidth > el.clientWidth; i++) {
    el.textContent = "…" + sep + morceaux.slice(i).join(sep);
  }
}
new ResizeObserver(() => { if (actif) majChemin(); }).observe($(".barre-etat"));

/* Barre d'outils : Exécuter reste au centre de la fenêtre. Si les boutons de gauche, avec leur texte,
   le poussent hors du centre, toute la barre passe en icônes seules. */
function ajusterBarreOutils() {
  const barre = $(".barre-outils");
  const bouton = [$("#btn-executer"), $("#btn-arreter")].find((b) => !b.hidden);
  if (!bouton) return;
  barre.classList.remove("icones-seules");
  const b = barre.getBoundingClientRect(), r = bouton.getBoundingClientRect();
  // Centre de la zone utile (marges de gauche et de droite pas forcément égales).
  const style = getComputedStyle(barre);
  const gauche = b.left + parseFloat(style.paddingLeft), droite = b.right - parseFloat(style.paddingRight);
  const decalage = (r.left + r.right) / 2 - (gauche + droite) / 2;
  if (decalage > 3) barre.classList.add("icones-seules");
  envoyerZonesBarre();
}
// macOS, barre de titre fusionnée : un clic hors des boutons de la barre déplace la fenêtre.
// Python doit donc savoir où sont les boutons.
function envoyerZonesBarre() {
  if (!document.body.classList.contains("barre-titre-mac") || !api || !api.zones_barre) return;
  const zones = [...document.querySelectorAll(".barre-outils button")]
    .filter((b) => !b.hidden && b.offsetParent)
    .map((b) => { const r = b.getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; });
  api.zones_barre(zones);
}
new ResizeObserver(ajusterBarreOutils).observe($(".barre-outils"));
// Le nom du fichier affiché à gauche (version web) ou le passage Exécuter ↔ Arrêter changent la place prise.
new MutationObserver(ajusterBarreOutils).observe($(".barre-outils"),
  { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ["hidden"] });

/* ------------------------------------------------------------------ *
 * Rappel d'enregistrer un fichier jamais enregistré                   *
 * ------------------------------------------------------------------ */
const DELAI_RAPPEL = 5 * 60 * 1000;

/* Toutes les 5 minutes, si l'élève a écrit depuis le dernier rappel : le bouton
   Enregistrer et le point de l'onglet s'allument un instant. Ni texte, ni fenêtre. */
setInterval(() => {
  const o = actif;
  if (!o || o.aUnFichier || !o.modifieDepuisRappel || !contenu(o).trim()) return;
  if (Date.now() - o.dernierRappel < DELAI_RAPPEL) return;
  o.modifieDepuisRappel = false;
  o.dernierRappel = Date.now();
  rappelerEnregistrement();
}, 20 * 1000);

function rappelerEnregistrement() {
  for (const el of [$("#groupe-enregistrer"), $("#onglets .onglet.actif")]) {
    if (!el) continue;
    el.classList.remove("rappel");
    void el.offsetWidth;  // relance l'animation
    el.classList.add("rappel");
    setTimeout(() => el.classList.remove("rappel"), 1200);  // l'animation dure 1,1 s
  }
}

/* ------------------------------------------------------------------ *
 * Démarrage                                                           *
 * ------------------------------------------------------------------ */
async function demarrer() {
  api = window.pywebview.api;
  infos = await api.demarrer();
  reglages = infos.reglages;
  LIMITES = infos.limites;
  fonctionsPython = new Set(infos.fonctions);
  Object.assign($("#zoom-curseur"), { min: LIMITES.taille_police[0], max: LIMITES.taille_police[1] });
  document.body.classList.add("os-" + infos.plateforme);
  document.body.classList.toggle("version-web", !!infos.web);
  document.body.classList.toggle("barre-titre-mac", !!infos.barreTitreMac);
  if (infos.barreTitreWindows) activerBarreTitreWindows();
  if (infos.enregistrerSous === false) $("#btn-plus-enregistrer").hidden = true;
  envoyerZoneEditeur();
  $("#numero-version").textContent = infos.version;
  $("#badge-version").dataset.aide = `Squama ${infos.version} · Python ${infos.python}`;
  $("#badge-version").onclick = aPropos;
  // Nouvelle version ? (application, et version web : le site qui l'héberge peut être en retard)
  if (api.mise_a_jour) setTimeout(verifierMiseAJour, 3000);
  // Version web : pas de fichiers récents ni de chemin (le navigateur ne donne pas les chemins).
  if (!api.fichiers_recents) $("#btn-recents").hidden = true;
  cheminDisponible = !!api.montrer_dans_dossier;
  placerIcones();
  appliquerReglages();
  creerEditeur();
  // Fichiers à ouvrir : celui donné au lancement, ou les onglets gardés par la version web.
  let initiaux = infos.onglets || [];
  const fichiers = infos.fichiers || [];
  for (const f of fichiers) if (f.erreur) notifier(f.erreur, "erreur");
  if (fichiers.some((f) => !f.erreur)) initiaux = fichiers.filter((f) => !f.erreur);
  for (const f of initiaux) {
    const o = creerOnglet({ nom: f.nom, contenu: f.contenu, ref: f.ref ?? null, aUnFichier: f.aUnFichier ?? f.ref != null });
    // Brouillon de la version web : modifications pas encore enregistrées dans le fichier.
    if (f.enregistre != null) o.docEnregistre = EditorState.create({ doc: f.enregistre }).doc;
  }
  if (!onglets.length) creerOnglet();
  activerOnglet(onglets[Math.min(Math.max(0, infos.ongletActif || 0), onglets.length - 1)]);
  document.body.classList.add("pret");
  ajusterBarreOutils();
  vue.focus();
}

/* Pour la version web : état des onglets, gardé comme brouillon dans le navigateur. */
function etatOnglets() {
  return {
    actif: onglets.indexOf(actif),
    onglets: onglets.map((o) => ({
      nom: o.nom, ref: o.ref, aUnFichier: o.aUnFichier, contenu: contenu(o),
      enregistre: estModifie(o) ? o.docEnregistre.toString() : null,
    })),
  };
}

/* Windows : la barre d'outils devient la barre de titre, comme sur Mac (et la barre d'accès
   rapide d'Office), avec les boutons de la fenêtre à droite. */
function activerBarreTitreWindows() {
  document.body.classList.add("barre-titre-windows");
  for (const b of document.querySelectorAll(".bouton-fenetre")) {
    b.onclick = () => api && api.commande_fenetre && api.commande_fenetre(b.dataset.commande);
  }
}
// Pour essayer ailleurs (navigateur, Mac) : ajouter #barre-windows à l'adresse.
if (location.hash.startsWith("#barre-windows")) document.addEventListener("DOMContentLoaded", () => activerBarreTitreWindows());

/* Commenter / Décommenter : entrées du clic droit sur le code (voir clic_droit.py). Le raccourci
   Ctrl/Cmd + / (alterner) vient des raccourcis par défaut de CodeMirror. Commenter ajoute « # »
   devant chaque ligne sélectionnée ; décommenter retire le « # » du début de ligne, s'il y en a un. */
function commenter(oui) {
  if (!vue) return;
  (oui ? lineComment : lineUncomment)(vue);
  vue.focus();
}
// Le menu du clic droit est celui du système : Python doit savoir si le clic est sur le code.
// - zone de l'éditeur (macOS, Linux : le menu s'ouvre dès l'appui, on compare la position) ;
// - « clic droit sur le code ou non », envoyé à l'appui (Windows : le menu s'ouvre au relâchement).
function envoyerZoneEditeur() {
  if (!api || !api.zone_editeur) return;
  const r = $("#editeur").getBoundingClientRect();
  api.zone_editeur([r.left, r.top, r.width, r.height]);
}
new ResizeObserver(envoyerZoneEditeur).observe($("#editeur"));
document.addEventListener("mousedown", (e) => {
  if (e.button === 2 && api && api.clic_droit_sur_code) api.clic_droit_sur_code(!!e.target.closest("#editeur"));
}, true);

/* macOS : menu « À propos de Squama ». Pas par-dessus une question en cours (enregistrer…). */
function aProposDepuisLeMenu() {
  if (!infos || (dialogueOuvert && !dialogueOuvert.classList.contains("a-propos"))) return;
  aPropos();
}

window.squama = { recevoir, demanderFermeture, etatOnglets, ouvrirFichiers, commenter, aPropos: aProposDepuisLeMenu };

if (window.pywebview && window.pywebview.api && window.pywebview.api.demarrer) demarrer();
else window.addEventListener("pywebviewready", demarrer, { once: true });

