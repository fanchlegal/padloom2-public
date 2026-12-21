import type { PageMeta } from '$lib/pages/registry';

// Une timeline n'est pas un formulaire : le pack apporte son propre éditeur plutôt que de
// passer par la page générique d'entités.
export const meta: PageMeta = { path: 'sequences/:id', label: 'Séquence' };
