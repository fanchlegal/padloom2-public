import type { PageMeta } from '$lib/pages/registry';

// Le patch de projecteurs garde une page dédiée plutôt que la page générique d'entités : le
// sélecteur de périphérique, l'éditeur de rôles et l'application d'un modèle ne rentrent pas
// dans un formulaire piloté par les huit types de champs. Déclaré côté backend par
// `entities.register("fixture", ..., page="/p/fixtures")`.
export const meta: PageMeta = { path: 'fixtures', label: 'Projecteurs' };
