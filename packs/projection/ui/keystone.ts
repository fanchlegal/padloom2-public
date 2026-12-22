// La correction du trapèze : où vont les quatre coins de l'image, et la transformation qui les y met.
// Testé par `keystone.test.mjs`.

/** Une position en part de l'écran : 0 à gauche ou en haut, 1 à droite ou en bas. */
export type Point = [number, number];
/** Les coins, dans le sens des aiguilles d'une montre depuis celui en haut à gauche. */
export type Quad = [Point, Point, Point, Point];

export const STRAIGHT: Quad = [
	[0, 0],
	[1, 0],
	[1, 1],
	[0, 1]
];

/** L'ouverture minimale à chaque coin, en part de la surface de l'écran : 2 % de haut sur toute la
 *  largeur, par exemple. En dessous, l'image est écrasée au point de disparaître. */
const MIN_OPENING = 0.02;

/** Quatre coins dans l'écran, dans l'ordre, sans creux ni croisement, et pas écrasés. */
function possible(quad: Quad): boolean {
	return quad.every(([x, y], i) => {
		const [bx, by] = quad[(i + 1) % 4];
		const [cx, cy] = quad[(i + 2) % 4];
		// On tourne toujours du même côté : c'est ce qui fait un quadrilatère convexe.
		const turn = (bx - x) * (cy - by) - (by - y) * (cx - bx);
		return x >= 0 && x <= 1 && y >= 0 && y <= 1 && turn >= MIN_OPENING;
	});
}

export const isStraight = (quad: Quad): boolean =>
	quad.every(([x, y], i) => x === STRAIGHT[i][0] && y === STRAIGHT[i][1]);

/** Amène un coin en `to`, ramené dans l'écran. Une forme impossible est refusée : rien ne bouge. */
export function moveCorner(quad: Quad, corner: number, [x, y]: Point): Quad {
	const to: Point = [Math.min(1, Math.max(0, x)), Math.min(1, Math.max(0, y))];
	const next = quad.map((point, i) => (i === corner ? to : point)) as Quad;
	return possible(next) ? next : quad;
}

/** Le calage gardé, ou l'image droite si ce qu'on relit ne tient pas debout. */
export function readQuad(data: unknown): Quad {
	const sound =
		Array.isArray(data) &&
		data.length === 4 &&
		data.every((p) => Array.isArray(p) && p.length === 2 && p.every(Number.isFinite));
	return sound && possible(data as Quad) ? (data as Quad) : STRAIGHT;
}

/** La transformation CSS (origine en haut à gauche) qui amène une boîte de `width` × `height` pixels
 *  sur ces quatre coins. C'est l'homographie qui envoie un carré sur un quadrilatère. */
export function transform(quad: Quad, width: number, height: number): string {
	if (isStraight(quad) || !width || !height) return 'none';
	const [[x0, y0], [x1, y1], [x2, y2], [x3, y3]] = quad.map(([x, y]) => [x * width, y * height]);
	const [ax, ay, bx, by] = [x1 - x2, y1 - y2, x3 - x2, y3 - y2];
	const [sx, sy] = [x0 - x1 + x2 - x3, y0 - y1 + y2 - y3];
	const det = ax * by - bx * ay; // jamais nul : le coin opposé est ouvert
	const g = (sx * by - bx * sy) / det;
	const h = (ax * sy - sx * ay) / det;
	const columns = [
		[(x1 - x0 + g * x1) / width, (y1 - y0 + g * y1) / width, 0, g / width],
		[(x3 - x0 + h * x3) / height, (y3 - y0 + h * y3) / height, 0, h / height],
		[0, 0, 1, 0],
		[x0, y0, 0, 1]
	];
	// Pas de notation « 1e-7 » arrondie : `toFixed` garde assez de chiffres pour la perspective.
	return `matrix3d(${columns
		.flat()
		.map((n) => n.toFixed(12))
		.join(',')})`;
}
