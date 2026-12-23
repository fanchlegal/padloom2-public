// Un QR code (ISO/IEC 18004) : octets, correction L, versions 1 à 40.
// ponytail: masque 0 toujours, au lieu d'essayer les huit et de garder le plus régulier. Les lecteurs
// acceptent les huit ; à revoir si un code se lit mal.

/** Par version : octets de correction par bloc, et nombre de blocs. */
const ECC = [
	7, 10, 15, 20, 26, 18, 20, 24, 30, 18, 20, 24, 26, 30, 22, 24, 28, 30, 28, 28, 28, 28, 30, 30, 26,
	28, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30
];
const BLOCKS = [
	1, 1, 1, 1, 1, 2, 2, 2, 2, 4, 4, 4, 4, 4, 6, 6, 6, 6, 7, 8, 8, 9, 9, 10, 12, 12, 12, 13, 14, 15,
	16, 17, 18, 19, 19, 20, 21, 22, 24, 25
];
/** Correction L et masque 0, avec leur propre code correcteur. */
const FORMAT = 0x77c4;

/** Octets d'une version, données et correction : ce que laissent les motifs fixes. */
function capacity(version: number): number {
	let bits = (16 * version + 128) * version + 64;
	if (version >= 2) {
		const n = Math.floor(version / 7) + 2;
		bits -= (25 * n - 10) * n - 55;
		if (version >= 7) bits -= 36;
	}
	return Math.floor(bits / 8);
}

/** Produit dans le corps à 256 éléments du QR code. */
function times(a: number, b: number): number {
	let z = 0;
	for (let i = 7; i >= 0; i--) {
		z = (z << 1) ^ ((z >>> 7) * 0x11d);
		z ^= ((b >>> i) & 1) * a;
	}
	return z;
}

/** Reed-Solomon : le reste de la division par (x - 1)(x - 2)(x - 4)… */
function correction(data: number[], length: number): number[] {
	const divisor: number[] = [...Array(length - 1).fill(0), 1];
	for (let i = 0, root = 1; i < length; i++, root = times(root, 2)) {
		for (let j = 0; j < length; j++) divisor[j] = times(divisor[j], root) ^ (divisor[j + 1] ?? 0);
	}
	const rest: number[] = Array(length).fill(0);
	for (const byte of data) {
		const factor = byte ^ rest.shift()!;
		rest.push(0);
		divisor.forEach((d, i) => (rest[i] ^= times(d, factor)));
	}
	return rest;
}

/** Les octets dans l'ordre du dessin : longueur, texte, remplissage, puis blocs entrelacés. */
function codewords(bytes: Uint8Array, version: number): number[] {
	const total = capacity(version);
	const count = BLOCKS[version - 1];
	const ecc = ECC[version - 1];
	const digits = (n: number, size: number) => n.toString(2).padStart(size, '0');
	let bits = '0100' + digits(bytes.length, version < 10 ? 8 : 16);
	for (const b of bytes) bits += digits(b, 8);
	const room = (total - count * ecc) * 8;
	bits += '0'.repeat(Math.min(4, room - bits.length));
	bits += '0'.repeat(-bits.length & 7);
	const data = bits.match(/.{8}/g)!.map((b) => parseInt(b, 2));
	for (let pad = 0xec; data.length < room / 8; pad ^= 0xec ^ 0x11) data.push(pad);

	// Les premiers blocs ont un octet de moins que les derniers.
	const short = Math.floor(total / count) - ecc;
	const shorts = count - (total % count);
	const blocks = Array.from({ length: count }, (_, i) =>
		data.splice(0, short + (i < shorts ? 0 : 1))
	);
	const checks = blocks.map((b) => correction(b, ecc));
	const out: number[] = [];
	for (let i = 0; i <= short; i++) for (const b of blocks) if (i < b.length) out.push(b[i]);
	for (let i = 0; i < ecc; i++) for (const c of checks) out.push(c[i]);
	return out;
}

/** Les cases noires, `[ligne][colonne]`, sans la marge blanche. `null` : texte trop long (2 953 octets). */
export function qr(text: string): boolean[][] | null {
	const bytes = new TextEncoder().encode(text);
	const version =
		1 +
		ECC.findIndex((ecc, i) => bytes.length + (i < 9 ? 2 : 3) <= capacity(i + 1) - ecc * BLOCKS[i]);
	if (version === 0) return null;

	const size = version * 4 + 17;
	const cells: (boolean | undefined)[][] = Array.from({ length: size }, () =>
		Array(size).fill(undefined)
	);
	const put = (x: number, y: number, dark: unknown) => {
		if (x >= 0 && y >= 0 && x < size && y < size) cells[y][x] = !!dark;
	};

	for (let i = 0; i < size; i++) {
		put(6, i, i % 2 === 0);
		put(i, 6, i % 2 === 0);
	}
	for (const [cx, cy] of [
		[3, 3],
		[size - 4, 3],
		[3, size - 4]
	]) {
		for (let dy = -4; dy <= 4; dy++) {
			for (let dx = -4; dx <= 4; dx++) {
				const ring = Math.max(Math.abs(dx), Math.abs(dy));
				put(cx + dx, cy + dy, ring !== 2 && ring !== 4);
			}
		}
	}
	if (version >= 2) {
		const n = Math.floor(version / 7) + 2;
		const step = Math.floor((version * 8 + n * 3 + 5) / (n * 4 - 4)) * 2;
		const at = [6, ...Array.from({ length: n - 1 }, (_, i) => size - 7 - (n - 2 - i) * step)];
		at.forEach((cy, i) =>
			at.forEach((cx, j) => {
				if (!i && (!j || j === n - 1)) return; // sous un repère d'angle
				if (!j && i === n - 1) return;
				for (let dy = -2; dy <= 2; dy++) {
					for (let dx = -2; dx <= 2; dx++) {
						put(cx + dx, cy + dy, Math.max(Math.abs(dx), Math.abs(dy)) !== 1);
					}
				}
			})
		);
	}
	for (let i = 0; i < 15; i++) {
		const dark = (FORMAT >>> i) & 1;
		if (i < 8) put(8, i < 6 ? i : i + 1, dark);
		else put(i === 8 ? 7 : 14 - i, 8, dark);
		if (i < 8) put(size - 1 - i, 8, dark);
		else put(8, size - 15 + i, dark);
	}
	put(8, size - 8, true);
	if (version >= 7) {
		let rest = version;
		for (let i = 0; i < 12; i++) rest = (rest << 1) ^ ((rest >>> 11) * 0x1f25);
		const info = (version << 12) | rest;
		for (let i = 0; i < 18; i++) {
			const a = size - 11 + (i % 3);
			const b = Math.floor(i / 3);
			put(a, b, (info >>> i) & 1);
			put(b, a, (info >>> i) & 1);
		}
	}

	// Les données, par colonnes de deux, en remontant puis en redescendant, depuis la droite.
	const stream = codewords(bytes, version);
	let bit = 0;
	for (let right = size - 1, up = true; right > 0; right -= 2, up = !up) {
		if (right === 6) right = 5;
		for (let i = 0; i < size; i++) {
			const y = up ? size - 1 - i : i;
			for (const x of [right, right - 1]) {
				if (cells[y][x] !== undefined) continue;
				const dark = ((stream[bit >>> 3] ?? 0) >>> (7 - (bit & 7))) & 1;
				cells[y][x] = !!dark !== ((x + y) % 2 === 0);
				bit++;
			}
		}
	}
	return cells as boolean[][];
}
