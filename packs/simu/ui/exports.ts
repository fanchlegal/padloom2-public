// Ce qui sort du simulateur : planche image d'un tableau, PDF de la série, niveaux DMX.
// Repris du prototype ; la planche porte en plus la mention « intention ».

import type { Project, Cue } from '../engine/types';
import { cueLabel } from './editor.svelte';

export const slug = (s: string): string =>
	(s || 'projet')
		.normalize('NFD')
		.replace(/[\u0300-\u036f]/g, '')
		.replace(/[^\w]+/g, '-')
		.replace(/^-|-$/g, '')
		.toLowerCase() || 'projet';

/** Planche 1920 × 1280 : l'image 1920 × 1080, puis le nom du tableau et son intention. */
export function sheet(P: Project, im: HTMLImageElement, c: Cue): HTMLCanvasElement {
	const k = document.createElement('canvas');
	k.width = 1920;
	k.height = 1280;
	const x = k.getContext('2d')!;
	x.fillStyle = '#111';
	x.fillRect(0, 0, 1920, 1280);
	x.drawImage(im, 0, 0, 1920, 1080);
	// L'image est une intention, pas une photo du plateau : on le dit sur chaque planche.
	x.fillStyle = '#8f8d89';
	x.font = '400 26px Barlow,system-ui,sans-serif';
	x.textAlign = 'right';
	x.fillText('Image d’intention — simulation, pas une photo du plateau', 1872, 1150);
	x.textAlign = 'left';
	x.fillStyle = '#fff';
	x.font = '700 46px Barlow,system-ui,sans-serif';
	const title = c.n + (cueLabel(P, c) !== c.n ? ' · variante ' + c.v : '');
	x.fillText(title, 48, 1150, 1100);
	x.fillStyle = '#c8c6c2';
	x.font = '400 30px Barlow,system-ui,sans-serif';
	let l = '',
		y = 1198;
	for (const w of (c.txt || '').split(/\s+/)) {
		if (x.measureText(l + w).width > 1820) {
			x.fillText(l, 48, y);
			l = '';
			y += 38;
			if (y > 1260) break;
		}
		l += w + ' ';
	}
	if (y <= 1260) x.fillText(l, 48, y);
	return k;
}

/** Un PDF d'une page par planche (JPEG), sans bibliothèque. */
export function pdf(js: Uint8Array[]): Blob {
	const en = new TextEncoder(),
		p: Uint8Array[] = [],
		off: number[] = [];
	let n = 0;
	const w = (d: string | Uint8Array) => {
			const b = typeof d == 'string' ? en.encode(d) : d;
			p.push(b);
			n += b.length;
		},
		ob = (i: number, f: () => void) => {
			off[i] = n;
			w(i + ' 0 obj\n');
			f();
			w('\nendobj\n');
		};
	w('%PDF-1.4\n');
	ob(1, () => w('<</Type/Catalog/Pages 2 0 R>>'));
	ob(2, () =>
		w(`<</Type/Pages/Count ${js.length}/Kids[${js.map((_, i) => 3 + i * 3 + ' 0 R').join(' ')}]>>`)
	);
	js.forEach((j, i) => {
		const a = 3 + i * 3,
			s = 'q 960 0 0 640 0 0 cm /I Do Q';
		ob(a, () =>
			w(
				`<</Type/Page/Parent 2 0 R/MediaBox[0 0 960 640]/Resources<</XObject<</I ${a + 1} 0 R>>>>/Contents ${a + 2} 0 R>>`
			)
		);
		ob(a + 1, () => {
			w(
				`<</Type/XObject/Subtype/Image/Width 1920/Height 1280/ColorSpace/DeviceRGB/BitsPerComponent 8/Filter/DCTDecode/Length ${j.length}>>stream\n`
			);
			w(j);
			w('\nendstream');
		});
		ob(a + 2, () => w(`<</Length ${s.length}>>stream\n${s}\nendstream`));
	});
	const x = n,
		t = js.length * 3 + 3;
	w(`xref\n0 ${t}\n0000000000 65535 f \n`);
	for (let i = 1; i < t; i++) w(String(off[i]).padStart(10, '0') + ' 00000 n \n');
	w(`trailer<</Size ${t}/Root 1 0 R>>\nstartxref\n${x}\n%%EOF`);
	return new Blob(p as BlobPart[], { type: 'application/pdf' });
}

/** Niveaux DMX des tableaux `cues`, rangés par adresse (0-255), guirlandes comprises, dans la
 * disposition par défaut du simulateur (l'intensité ; R, V, B × niveau pour un PAR LED) : pour
 * une autre console.
 * Dans padloom2, ce sont les mémoires qui portent les niveaux. */
export function dmx(P: Project, cues: Cue[]) {
	return {
		projet: P.nom,
		univers: 1,
		tableaux: cues.map((c) => {
			const d: Record<number, number> = {};
			for (const f of P.fx) {
				const l = (c.lv[f.id] || 0) / 100;
				if (f.t == 'led') {
					const h = c.co[f.id] || '#ffffff';
					[1, 3, 5].forEach(
						(i, k) => (d[f.ad + k] = Math.round(parseInt(h.slice(i, i + 2), 16) * l))
					);
				} else d[f.ad] = Math.round(l * 255);
			}
			for (const g of P.gu)
				for (let i = 0; i < g.nb; i++) {
					const l = (c.g[g.id]?.l[i] || 0) / 100,
						h = c.g[g.id]?.c?.[i] || g.c[i];
					[1, 3, 5].forEach(
						(q, k) => (d[g.ad + i * 3 + k] = Math.round(parseInt(h.slice(q, q + 2), 16) * l))
					);
				}
			return { nom: c.n, variante: c.v, fondu: c.fd, niveaux: d };
		})
	};
}

export const toBlob = (k: HTMLCanvasElement, type: string, q?: number): Promise<Blob> =>
	new Promise((r, e) => k.toBlob((b) => (b ? r(b) : e(new Error('Image vide'))), type, q));

/** Propose un fichier au téléchargement. */
export function give(name: string, b: Blob): void {
	const a = document.createElement('a');
	a.href = URL.createObjectURL(b);
	a.download = name;
	a.click();
	setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
