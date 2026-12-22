// Les calculs de la couche du fond, à part pour être testés (`mix.test.mjs`).

/** En dessous, une vidéo vient d'être lancée, pas retrouvée : elle part de son début, sans perdre
 *  les secondes qu'elle a mises à se charger. */
const FRESH_S = 2.5;

/** Où prendre une vidéo demandée il y a `since` secondes. */
export const startAt = (since: number): number => (since > FRESH_S ? since : 0);

/** Le volume de chaque écran d'une pile (du dessous au dessus), d'après leur opacité : on entend
 *  chacun autant qu'on le voit. */
export function loudness(opacities: number[]): number[] {
	let uncovered = 1;
	const volumes: number[] = [];
	for (const opacity of [...opacities].reverse()) {
		volumes.unshift(uncovered * opacity);
		uncovered *= 1 - opacity;
	}
	return volumes;
}
