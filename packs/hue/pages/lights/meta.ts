import type { PageMeta } from '$lib/pages/registry';

// Page dédiée : la découverte en direct sur le bridge ne rentre pas dans le formulaire
// générique d'entités.
export const meta: PageMeta = { path: 'hue-lights', label: 'Lampes Hue' };
