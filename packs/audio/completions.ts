import type { Completion } from '@codemirror/autocomplete';

// Complétions de `pl.audio.*` dans l'éditeur de code d'un bloc — miroir de
// `packs/audio/pl_api.py`, à tenir synchronisé avec lui. Déplacées du noyau en R4b.
export const completions: Record<string, Completion[]> = {
	audio: [
		{
			label: 'play',
			type: 'method',
			detail: '(file_path, *, channel="principal", mode="exclusive")'
		},
		{ label: 'stop', type: 'method', detail: '(channel)' },
		{ label: 'set_volume', type: 'method', detail: '(channel, volume)  // 0..1' },
		{
			label: 'set_lowpass',
			type: 'method',
			detail: '(channel, position)  // 1 = ouvert, 0 = fermé'
		},
		{
			label: 'set_highpass',
			type: 'method',
			detail: '(channel, position)  // 1 = ouvert, 0 = fermé ; se cumule avec set_lowpass'
		},
		{
			label: 'set_eq_low',
			type: 'method',
			detail: '(channel, gain)  // 0.5 = intact, 0 = coupé, 1 = poussé'
		},
		{
			label: 'set_eq_mid',
			type: 'method',
			detail: '(channel, gain)  // 0.5 = intact, 0 = coupé, 1 = poussé'
		},
		{
			label: 'set_eq_high',
			type: 'method',
			detail: '(channel, gain)  // 0.5 = intact, 0 = coupé, 1 = poussé'
		},
		{
			label: 'set_delay',
			type: 'method',
			detail: '(channel, mix, time_ms=375, feedback=0.35)  // mix 0 coupe'
		},
		{
			label: 'set_reverb',
			type: 'method',
			detail: '(channel, mix, size=0.6, damping=0.5)  // mix 0 coupe'
		}
	]
};
