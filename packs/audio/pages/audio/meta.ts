import type { PageMeta } from '$lib/pages/registry';

// La sortie audio était un encart de la page Périphériques du noyau ; c'est un réglage de ce
// pack, il vient donc avec lui (R4b). Retirer le pack fait disparaître la page et son entrée
// de navigation.
export const meta: PageMeta = { path: 'audio', label: 'Sortie audio', nav: 'Sortie audio' };
