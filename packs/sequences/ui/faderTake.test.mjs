// node --test packs/sequences/ui/faderTake.test.mjs  (lancé aussi par backend/tests/test_sequences_fader_take.py)

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { FaderTake } from './faderTake.ts';

// Un fader monté à la main de 0 à 1 en 2 s, comme le Player l'envoie (une valeur toutes les 30 ms).
function raise(take, t0, from, to, seconds) {
	const out = [];
	const n = Math.round(seconds / 0.03);
	for (let i = 0; i <= n; i++) out.push(...take.push(t0 + i * 0.03, from + ((to - from) * i) / n));
	return out;
}

test('un fader monté en 2 s donne une douzaine de points, départ et arrivée compris', () => {
	const take = new FaderTake();
	const points = [...raise(take, 0, 0, 1, 2), ...take.stop()];
	assert.equal(points[0].v, 0);
	assert.equal(points.at(-1).v, 1);
	assert.ok(points.length <= 12, `${points.length} points`);
	// Entre deux points, le fader réel ne s'est éloigné du dernier point posé que de moins de STEP.
	for (let i = 1; i < points.length; i++) assert.ok(points[i].v - points[i - 1].v < 0.1 + 0.02);
	console.log(`fader 0→1 en 2 s : 67 valeurs reçues → ${points.length} points`);
});

test('le rebroussement est gardé, même sous le pas', () => {
	const take = new FaderTake();
	const points = [...raise(take, 0, 0.5, 0.55, 0.3), ...raise(take, 0.33, 0.55, 0.5, 0.3), ...take.stop()];
	assert.deepEqual(
		points.map((p) => Math.round(p.v * 100)),
		[50, 55, 50]
	);
});

test("rien n'est posé deux fois à l'arrêt, et une valeur tenue en butée est ignorée", () => {
	const take = new FaderTake();
	assert.equal(take.push(0, 1).length, 1);
	assert.equal(take.push(0.03, 1).length, 0);
	assert.deepEqual(take.stop(), []);
	assert.deepEqual(take.stop(), []);
});

test("pas de départ à la valeur où le fader était resté ; un départ ailleurs est posé", () => {
	const take = new FaderTake();
	const points = [...raise(take, 0, 0, 0.3, 0.6), ...take.stop()];
	const last = points.at(-1);
	assert.equal(last.v, 0.3);
	// Nouveau geste qui repart de 0,3 : rien n'est reposé à 0,3.
	const again = [...raise(take, 5, 0.3, 0.4, 0.3), ...take.stop()];
	assert.ok(again.every((p) => p.v !== 0.3), JSON.stringify(again));
	// Un geste qui démarre ailleurs (fader bougé par un rejeu, une autre prise) pose son départ.
	assert.deepEqual(take.push(9, 0.8), [{ t: 9, v: 0.8 }]);
});

test("un point de pas est daté à mi-chemin du point d'avant", () => {
	const take = new FaderTake();
	take.push(0, 0);
	assert.deepEqual(take.push(1, 0.05), []);
	assert.deepEqual(take.push(2, 0.1), [{ t: 1, v: 0.1 }]);
});

// Rejoué, chaque point tient sa valeur jusqu'au suivant : écart max entre le fader réel et le rejeu.
function replayGap(samples, points) {
	let gap = 0;
	for (const s of samples) {
		const held = points.filter((p) => p.t <= s.t + 1e-9).at(-1);
		gap = Math.max(gap, Math.abs(s.v - held.v));
	}
	return gap;
}

test("au rejeu, l'écart au fader réel reste sous la moitié du pas", () => {
	const take = new FaderTake();
	const samples = [];
	const points = [];
	const n = Math.round(2 / 0.03);
	for (let i = 0; i <= n; i++) {
		const s = { t: i * 0.03, v: i / n };
		samples.push(s);
		points.push(...take.push(s.t, s.v));
	}
	points.push(...take.stop());
	const gap = replayGap(samples, points);
	console.log(`écart au rejeu, 0→1 en 2 s : ${Math.round(gap * 255)}/255 (${points.length} points)`);
	assert.ok(gap <= 0.1 / 2 + 0.02, `écart ${gap}`);
});
