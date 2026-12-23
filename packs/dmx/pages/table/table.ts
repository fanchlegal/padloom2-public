import type { Fixture } from '../../types';

export const CHANNELS = 512;

export interface Order {
	n: number;
	canaux: Record<number, number>;
	rendre: boolean;
	/** Date de la lumière d'avant un redémarrage à remettre. */
	remettre?: number;
	/** Ne plus proposer aucune de ces lumières. */
	ecarter?: boolean;
}

/** Les faders bougés ici et pas encore confirmés. Un fader glissé donne des dizaines de valeurs par
 *  seconde : seule la dernière de chaque canal part. Et tant que le serveur n'a pas répondu, l'état
 *  qu'il envoie est en retard : le suivre ferait reculer le fader sous le doigt. */
export class Moves {
	private waiting: Record<number, number> = {};
	/** canal -> numéro de l'ordre qui porte sa dernière valeur. */
	private carried = new Map<number, number>();
	private n = 0;

	move(channel: number, value: number): void {
		this.waiting[channel] = value;
		this.carried.set(channel, this.n + 1);
	}

	/** Ce qu'il faut envoyer maintenant, ou `null` s'il n'y a rien. `more` : ce qu'un bouton demande. */
	take(more?: Partial<Order>): Order | null {
		if (!more && Object.keys(this.waiting).length === 0) return null;
		const order = { n: ++this.n, canaux: this.waiting, rendre: false, ...more };
		this.waiting = {};
		return order;
	}

	/** Le serveur a exécuté tous les ordres jusqu'à `n`. */
	confirm(n: number): void {
		for (const [channel, order] of this.carried) if (order <= n) this.carried.delete(channel);
	}

	pending(channel: number): boolean {
		return this.carried.has(channel);
	}

	/** Liaison perdue : ce qui n'est pas parti ne partira pas, la lumière sauterait au retour. */
	forget(): void {
		this.waiting = {};
		this.carried.clear();
	}
}

/** Qui répond à chaque canal de ce périphérique : « PAR Cour red ». Plusieurs projecteurs peuvent
 *  partager une adresse. Index 0 = canal 1. */
export function channelNames(fixtures: Fixture[], deviceId: number | null): string[] {
	const names: string[][] = Array.from({ length: CHANNELS }, () => []);
	for (const f of fixtures) {
		if (f.device_id !== deviceId) continue;
		for (const [role, offset] of Object.entries(f.roles))
			names[f.base_channel + offset - 1]?.push(`${f.name} ${role}`);
	}
	return names.map((list) => list.join(' / '));
}

/** Les canaux à montrer : un numéro donne ce canal, un texte ceux dont le nom contient tous les mots. */
export function search(query: string, names: string[]): number[] {
	const text = query.trim().toLowerCase();
	const all = Array.from({ length: CHANNELS }, (_, i) => i + 1);
	if (/^\d+$/.test(text)) return all.filter((c) => c === Number(text));
	const words = text.split(/\s+/);
	return all.filter((c) => words.every((w) => names[c - 1].toLowerCase().includes(w)));
}
