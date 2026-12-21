// ponytail : service worker vide (juste un handler `fetch` qui laisse passer la requête telle
// quelle) — sert uniquement à satisfaire le critère d'installabilité PWA de Chrome ("service
// worker enregistré avec un handler fetch"), pas à mettre le site en cache hors ligne. padloom2
// est un outil réseau local, inutilisable sans connexion au serveur de toute façon — pas de besoin
// réel de fonctionnement hors ligne à couvrir ici.
self.addEventListener('fetch', () => {});
