import type { Completion } from '@codemirror/autocomplete';

// Complétions de `pl.dmx.*` — miroir du `pl_api` de ce pack (R4b).
export const completions: Record<string, Completion[]> = {
	dmx: [
		{
			label: 'send',
			type: 'method',
			detail: '(device_id, channel_values: dict[int, int])'
		}
	]
};
