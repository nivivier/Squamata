/* Squamata (version web) — exécution des programmes Python dans un « worker ».
 *
 * Le worker tourne à côté de la page : un programme long ou une boucle infinie
 * ne fige pas l'interface. Python vient de Pyodide (dossier pyodide/).
 *
 * Mémoire partagée avec la page (si le navigateur l'autorise, voir api-web.js) :
 *   controle[0] : état de la saisie (0 = rien, 1 = réponse prête, 2 = arrêt demandé)
 *   controle[1] : longueur de la réponse (en octets, dans « donnees »)
 *   controle[2] : nombre de paquets de texte envoyés mais pas encore affichés
 *   interruption[0] = 2 : demande à Python de s'arrêter (KeyboardInterrupt)
 */
import { loadPyodide } from "./pyodide/pyodide.mjs";

const INTERVALLE_ENVOI = 30;      // ms entre deux paquets de texte
const TAILLE_MAX_PAQUET = 20000;  // caractères
const PAQUETS_EN_ATTENTE_MAX = 3; // au-delà, Python attend que la page ait affiché

let pyodide = null;
let executer = null;
let controle = null, donnees = null;
let tampon = "", dernierEnvoi = 0;
let numero = 0; // numéro de l'exécution en cours, joint à chaque message (voir api-web.js)
const decodeur = new TextDecoder();

function envoyerTexte() {
  if (!tampon) return;
  if (controle) {
    // La page n'affiche pas aussi vite qu'une boucle peut écrire : on attend un peu.
    while (Atomics.load(controle, 2) >= PAQUETS_EN_ATTENTE_MAX) {
      Atomics.wait(controle, 2, Atomics.load(controle, 2), 50);
      if (Atomics.load(controle, 0) === 2) break;
    }
    Atomics.add(controle, 2, 1);
  }
  postMessage({ type: "texte", texte: tampon, numero });
  tampon = "";
  dernierEnvoi = Date.now();
}

function ecrire(texte) {
  tampon += texte;
  if (tampon.length >= TAILLE_MAX_PAQUET || Date.now() - dernierEnvoi >= INTERVALLE_ENVOI) envoyerTexte();
}

function lireLigne() {
  envoyerTexte();
  if (!controle) {
    postMessage({ type: "sansSaisie", numero });
    return undefined; // devient None en Python (null deviendrait « jsnull »)
  }
  postMessage({ type: "attente", numero });
  Atomics.wait(controle, 0, 0);
  const etat = Atomics.load(controle, 0);
  const longueur = Atomics.load(controle, 1);
  Atomics.store(controle, 0, 0);
  if (etat === 2) return undefined; // « Arrêter » : None en Python
  return decodeur.decode(donnees.slice(0, longueur));
}

async function demarrer(message) {
  if (message.partage) {
    controle = new Int32Array(message.partage.controle);
    donnees = new Uint8Array(message.partage.donnees);
  }
  pyodide = await loadPyodide({ indexURL: new URL("./pyodide/", import.meta.url).href });
  if (message.partage) pyodide.setInterruptBuffer(new Uint8Array(message.partage.interruption));
  pyodide.setStdout({ write: (o) => { ecrire(decodeur.decode(o)); return o.length; } });
  pyodide.setStderr({ write: (o) => { ecrire(decodeur.decode(o)); return o.length; } });

  // Les fichiers Python de Squamata (dont les explications d'erreur) vont sur le disque virtuel.
  // (dans python.json, car beaucoup d'hébergeurs refusent d'envoyer des fichiers .py)
  const reponse = await fetch(new URL("python.json", import.meta.url), { cache: "no-cache" }); // revérifié : jamais une ancienne version
  if (!reponse.ok) throw new Error("le fichier python.json est introuvable (erreur " + reponse.status + ")");
  const FS = pyodide.FS;
  FS.mkdirTree("/home/pyodide/squamata");
  for (const [nom, texte] of Object.entries(await reponse.json())) {
    FS.writeFile("/home/pyodide/" + nom, texte);
  }
  pyodide.runPython("import sys; sys.path.insert(0, '/home/pyodide')");
  executer = pyodide.pyimport("execution_web").executer;
  // Prépare les explications d'erreur dès maintenant (première erreur plus rapide).
  pyodide.runPython("import squamata.erreurs");
  postMessage({ type: "pret", python: pyodide.runPython("import sys; sys.version.split()[0]") });
}

function lancer(message) {
  numero = message.numero;
  tampon = "";
  dernierEnvoi = Date.now();
  let code = 1;
  try {
    code = executer(message.source, message.nom, message.autres || "{}", ecrire, lireLigne,
                    (info) => { envoyerTexte(); postMessage({ type: "erreur", info: JSON.parse(info), numero }); },
                    (fichiers) => postMessage({ type: "fichiers", fichiers: JSON.parse(fichiers), numero }));
  } catch (e) {
    ecrire("\n" + String(e) + "\n");
  }
  envoyerTexte();
  postMessage({ type: "fin", code, numero });
}

onmessage = async (e) => {
  const message = e.data;
  try {
    if (message.type === "init") await demarrer(message);
    else if (message.type === "executer") lancer(message);
  } catch (err) {
    postMessage({ type: "echec", message: String(err && err.message || err) });
  }
};
