import { request } from '$lib/api';

/** Formes d'onde (pics normalisés 0..1) des fichiers audio des blocs, chargées une fois par fichier. */
export class WaveformCache {
	data = $state<Record<string, number[]>>({});
	#requested = new Set<string>();

	request(file: string) {
		if (this.#requested.has(file)) return;
		this.#requested.add(file);
		waveformOf(file, 600)
			.then((r) => (this.data = { ...this.data, [file]: r.bars }))
			.catch(() => this.#requested.delete(file)); // fichier illisible : on réessaiera au prochain ajout
	}
}

/** La forme d'onde d'un fichier, si un pack sait la calculer.
 *
 *  Appel HTTP direct plutôt qu'import : la timeline sait afficher une forme d'onde, mais ne
 *  dépend pas du pack qui la produit. Sans ce pack, la route répond 404 et le bloc s'affiche
 *  sans onde — un pack n'importe jamais un autre pack (cf. DEC-81). */
async function waveformOf(file: string, bars = 80): Promise<{ bars: number[] }> {
	return request<{ bars: number[] }>(
		`/api/audio/waveform?file=${encodeURIComponent(file)}&bars=${bars}`
	);
}
