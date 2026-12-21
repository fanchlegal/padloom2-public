import type { PackMeta } from '$lib/packs/components';

// Comment ce pack se nomme dans l'interface. Sans ce fichier, le noyau affiche le nom du
// dossier : il ne connaît aucun libellé de domaine (invariant 1).
export const meta: PackMeta = {
	label: 'Planificateur',
	order: 60
};
