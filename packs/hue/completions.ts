import type { Completion } from '@codemirror/autocomplete';

// Complétions de `pl.hue.*` — miroir du `pl_api` de ce pack.
export const completions: Record<string, Completion[]> = {
	hue: [
		{ label: 'set_brightness', type: 'method', detail: '(light_entity_id, bri)' },
		{ label: 'set_power', type: 'method', detail: '(light_entity_id, on)' }
	]
};
