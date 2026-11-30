/* Squamata (version web) — service worker de secours.
 *
 * input() et le bouton Arrêter ont besoin que la page soit « isolée » (en-têtes
 * Cross-Origin-Opener-Policy et Cross-Origin-Embedder-Policy). Le fichier .htaccess
 * les ajoute sur un serveur Apache ; si l'hébergeur ne le permet pas, ce service
 * worker les ajoute lui-même à chaque fichier du site.
 */
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));

self.addEventListener("fetch", (e) => {
  const requete = e.request;
  if (requete.cache === "only-if-cached" && requete.mode !== "same-origin") return;
  if (new URL(requete.url).origin !== self.location.origin) return;
  e.respondWith(fetch(requete).then((reponse) => {
    if (reponse.status === 0) return reponse;
    const entetes = new Headers(reponse.headers);
    entetes.set("Cross-Origin-Opener-Policy", "same-origin");
    entetes.set("Cross-Origin-Embedder-Policy", "require-corp");
    entetes.set("Cross-Origin-Resource-Policy", "same-origin");
    return new Response(reponse.body, { status: reponse.status, statusText: reponse.statusText, headers: entetes });
  }));
});
