import type { Component } from 'svelte';

import type { ConfigField } from '$lib/blocks/node-kinds';

// Types de champs apportés par les packs, au-delà des huit du vocabulaire figé (invariant 4).
//
// Le vocabulaire reste fermé côté noyau ; un pack peut en revanche apporter un rendu pour ce
// qui n'y rentre pas — un navigateur de fichiers avec envoi, par exemple. Le noyau ne sait pas
// ce que c'est : il rend ce qu'on lui a donné, et affiche un champ texte si le pack a été
// retiré (la valeur reste modifiable, jamais perdue).

export interface FieldProps {
	field: ConfigField;
	value: unknown;
	onChange: (value: unknown) => void;
}

const modules = import.meta.glob<{ default: Component<FieldProps> }>(
	'../../../../packs/*/fields/*.svelte',
	{ eager: true }
);

const registry: Record<string, Component<FieldProps>> = {};
for (const [path, module] of Object.entries(modules)) {
	const type = path
		.split('/')
		.pop()!
		.replace(/\.svelte$/, '');
	registry[type] = module.default;
}

export function fieldComponent(type: string): Component<FieldProps> | undefined {
	return registry[type];
}
