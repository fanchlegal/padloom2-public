import type { Completion } from '@codemirror/autocomplete';

// Complétions de `pl.midi.*` — miroir du `pl_api` de ce pack (R4b).
export const completions: Record<string, Completion[]> = {
	midi: [
		{
			label: 'send',
			type: 'method',
			detail: '(device_id, message_type, **kwargs)'
		}
	]
};
