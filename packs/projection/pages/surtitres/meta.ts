import type { PageMeta } from '$lib/pages/registry';

// Au menu par son type d'entité (`page` dans `__init__.py`). Une page à part plutôt que la page
// générique : on y voit le découpage et les numéros, dont « Aller au surtitre n° » a besoin.
export const meta: PageMeta = { path: 'surtitres', label: 'Surtitres' };
