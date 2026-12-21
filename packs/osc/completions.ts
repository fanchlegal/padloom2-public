import type { Completion } from '@codemirror/autocomplete';

// Complétions de `pl.osc.*` — miroir du `pl_api` de ce pack (R4b).
export const completions: Record<string, Completion[]> = {
	osc: [
		{
			label: 'send',
			type: 'method',
			detail: '(device_id, address, args=None)'
		}
	]
};
