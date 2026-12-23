/** Au-delà, un message est resté bloqué en route (wifi coupé, page gelée par le téléphone). */
export const LATE_MS = 3000;

/** L'heure du serveur vue d'ici, le temps d'une connexion. L'horloge du téléphone n'a pas à être à
 *  l'heure : on retient le plus petit écart constaté, celui du message le plus rapide. */
export class ServerClock {
	#offset = Infinity;

	/** Note un message daté de `t` (secondes du serveur), reçu à `now` (ms). Faux : il arrive trop tard. */
	fresh(t: number, now: number): boolean {
		this.#offset = Math.min(this.#offset, now - t * 1000);
		return now - t * 1000 - this.#offset < LATE_MS;
	}

	/** L'heure du serveur, en secondes. */
	at(now: number): number {
		return (now - this.#offset) / 1000;
	}
}
