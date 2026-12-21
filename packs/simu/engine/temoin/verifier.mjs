// Compare l'image des tableaux du projet d'exemple aux images témoins de ce dossier.
// À lancer après toute modification du moteur.
//
//   node packs/simu/engine/temoin/verifier.mjs http://localhost:5173/p/simu
//   node packs/simu/engine/temoin/verifier.mjs http://127.0.0.1:8765/index.html --ecrire
//
// La première forme rend la page `/p/simu` (serveur de dev lancé) ; la seconde rend le
// prototype (`prototype/` servi en local) et réécrit les témoins. Il faut Google Chrome et le
// paquet `playwright-core` (`NODE_PATH=$(npm root -g)` s'il est installé globalement).
// Le rendu dépend de la carte graphique : un témoin vaut pour la machine qui l'a produit.

import { readFileSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const { chromium } = require('playwright-core');
const [url, flag] = process.argv.slice(2);
const dir = new URL('.', import.meta.url);
const W = 960; // assez pour voir une différence, assez léger pour le dépôt
const N = 64;

const browser = await chromium.launch({
	channel: 'chrome',
	headless: true,
	args: ['--use-angle=metal', '--ignore-gpu-blocklist']
});
const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
await page.goto(url);
// Prototype : `window.__t` ; page de padloom2 (mode dev) : `window.__simu`.
await page.waitForFunction(() => window.__t?.P || window.__simu?.P, null, { timeout: 30000 });
const shots = await page.evaluate(
	async ([W, N]) => {
		const out = [];
		const r = window.__t ?? window.__simu;
		// La page ouvre le spectacle du projet courant : on lui redonne l'exemple.
		if (window.__simu) {
			r.P = await (await fetch('/api/simu/exemple')).json();
			r.rebuild();
		}
		for (const cue of r.P.cues) {
			const s = await r.shot(cue, W, N);
			out.push(typeof s === 'string' ? s : s.src);
		}
		return out;
	},
	[W, N]
);

let failed = false;
for (const [i, shot] of shots.entries()) {
	const file = new URL(`tableau-${i + 1}.png`, dir);
	if (flag === '--ecrire') {
		writeFileSync(file, Buffer.from(shot.split(',')[1], 'base64'));
		console.log(`écrit ${file.pathname}`);
		continue;
	}
	const ref = 'data:image/png;base64,' + readFileSync(file).toString('base64');
	const diff = await page.evaluate(
		async ([a, b]) => {
			const px = async (src) => {
				const im = new Image();
				im.src = src;
				await im.decode();
				const c = new OffscreenCanvas(im.width, im.height).getContext('2d');
				c.drawImage(im, 0, 0);
				return c.getImageData(0, 0, im.width, im.height).data;
			};
			const [x, y] = [await px(a), await px(b)];
			if (x.length !== y.length) return { max: 255, share: 1 };
			let max = 0,
				off = 0;
			for (let k = 0; k < x.length; k++) {
				const d = Math.abs(x[k] - y[k]);
				max = Math.max(max, d);
				if (d > 3) off++;
			}
			return { max, share: off / x.length };
		},
		[shot, ref]
	);
	// Le bruit de tramage (±1) peut varier d'un pilote à l'autre ; au-delà de 0,1 % de valeurs
	// écartées de plus de 3 niveaux, l'image a changé.
	const ok = diff.share < 0.001;
	failed ||= !ok;
	console.log(
		`tableau ${i + 1} : ${ok ? 'identique' : 'DIFFÉRENT'} (écart max ${diff.max}, ${(diff.share * 100).toFixed(3)} % des valeurs)`
	);
}
await browser.close();
process.exit(failed ? 1 : 0);
