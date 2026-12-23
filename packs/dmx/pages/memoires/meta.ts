import type { PageMeta } from '$lib/pages/registry';

// Une page à part plutôt que la page générique d'entités : une mémoire se règle projecteur par
// projecteur, pas en tapant des canaux. Déclarée côté backend par `register("scene", page=…)`.
export const meta: PageMeta = { path: 'memoires', label: 'Mémoires' };
