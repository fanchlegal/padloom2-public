// node --test packs/simu/ui/scenes.test.mjs  (lancé aussi par backend/tests/test_simu_scenes.py)

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { channels, dropDimmer, reconcileScenes, scaleAll } from './scenes.ts';

const fx = [
	{ id: 1, t: 'pc', fixture_id: 10 },
	{ id: 2, t: 'led', fixture_id: 20 },
	{ id: 3, t: 'pc', fixture_id: null }
];
const fixtures = [
	{ id: 10, name: 'Face', device_id: 1, base_channel: 5, roles: { dimmer: 0 }, category: null },
	{
		id: 20,
		name: 'Contre',
		device_id: 1,
		base_channel: 10,
		roles: { dimmer: 0, red: 1, green: 2, blue: 3 },
		category: null
	}
];
const patch = new Map(fixtures.map((p) => [p.id, p]));
const cue = (o = {}) => ({
	id: 't1',
	n: 'Nuit',
	v: 'A',
	lv: { 1: 50, 2: 100, 3: 80 },
	co: { 2: '#ff8000' },
	scene_id: 7,
	...o
});
const scene = (entries, name = 'Nuit') => ({ id: 7, name, entries });
const e = (channel, value, device_id = 1) => ({ device_id, channel, value });
const val = (s, ch) => s.entries.find((x) => x.channel === ch)?.value;

test('du tableau aux canaux : niveau sur dimmer, couleur LED sur rouge-vert-bleu', () => {
	const ch = channels(cue(), fx, patch);
	assert.deepEqual(
		[...ch],
		[
			['1:5', 128],
			['1:10', 255],
			['1:11', 255],
			['1:12', 128],
			['1:13', 0]
		]
	);
});

test('chaque octet fait l’aller-retour sans bouger', () => {
	for (let v = 0; v <= 255; v++) {
		const c = cue({ lv: {} });
		reconcileScenes([c], fx, fixtures, [scene([e(5, v)])], new Map());
		assert.equal(channels(c, fx, patch).get('1:5'), v, `octet ${v} (${c.lv[1]} %)`);
		assert.ok((c.lv[1] ?? 0) <= 100);
	}
});

test('première lecture : la mémoire fait foi, canal absent = 0', () => {
	const c = cue();
	const { push } = reconcileScenes(
		[c],
		fx,
		fixtures,
		[scene([e(5, 255), e(11, 0), e(12, 255), e(13, 0)], 'Aube')],
		new Map()
	);
	assert.deepEqual(push, []);
	assert.equal(c.lv[1], 100);
	assert.equal(c.lv[2], 0, 'dimmer absent : 0');
	assert.equal(c.co[2], '#00ff00');
	assert.equal(c.lv[3], 80, 'hors patch : pas touché');
	assert.equal(c.n, 'Aube');
});

test('qui a bougé gagne, canal par canal', () => {
	const seen = new Map(),
		c = cue();
	reconcileScenes([c], fx, fixtures, [scene([e(5, 128)])], seen);
	// changé à la console
	assert.deepEqual(reconcileScenes([c], fx, fixtures, [scene([e(5, 200)])], seen).push, []);
	assert.equal(channels(c, fx, patch).get('1:5'), 200);
	// changé dans le simulateur : la mémoire reçoit le tableau entier, zéros compris
	c.lv[1] = 10;
	const { push } = reconcileScenes([c], fx, fixtures, [scene([e(5, 200)])], seen);
	assert.equal(push.length, 1);
	assert.equal(val(push[0], 5), 26);
	assert.equal(val(push[0], 10), 0);
	// l'écriture a pris : plus rien à envoyer
	assert.deepEqual(reconcileScenes([c], fx, fixtures, [push[0]], seen).push, []);
});

test('les deux côtés ont bougé sur des canaux différents : chacun garde le sien', () => {
	const seen = new Map(),
		c = cue();
	reconcileScenes([c], fx, fixtures, [scene([e(5, 128), e(10, 255)])], seen);
	c.lv[2] = 50; // simulateur : la LED
	const { push } = reconcileScenes([c], fx, fixtures, [scene([e(5, 0), e(10, 255)])], seen);
	assert.equal(c.lv[1], 0, 'la console a éteint la face');
	assert.equal(val(push[0], 5), 0);
	assert.equal(val(push[0], 10), 128);
});

test('les canaux que le simulateur ne donne pas restent dans la mémoire', () => {
	const seen = new Map(),
		c = cue();
	reconcileScenes([c], fx, fixtures, [scene([e(5, 128), e(99, 42), e(5, 7, 2)])], seen);
	c.lv[1] = 0;
	const { push } = reconcileScenes(
		[c],
		fx,
		fixtures,
		[scene([e(5, 128), e(99, 42), e(5, 7, 2)])],
		seen
	);
	assert.equal(val(push[0], 99), 42);
	assert.ok(push[0].entries.some((x) => x.device_id === 2 && x.value === 7));
});

test('une écriture refusée revient à la valeur de padloom2, sans boucle', () => {
	const seen = new Map(),
		c = cue();
	reconcileScenes([c], fx, fixtures, [scene([e(5, 128)])], seen);
	c.lv[1] = 10;
	reconcileScenes([c], fx, fixtures, [scene([e(5, 128)])], seen); // envoi refusé
	assert.deepEqual(reconcileScenes([c], fx, fixtures, [scene([e(5, 128)])], seen).push, []);
	assert.equal(channels(c, fx, patch).get('1:5'), 128);
});

test('renommer d’un côté renomme de l’autre', () => {
	const seen = new Map(),
		c = cue();
	reconcileScenes([c], fx, fixtures, [scene([])], seen);
	reconcileScenes([c], fx, fixtures, [scene([], 'Orage')], seen);
	assert.equal(c.n, 'Orage');
	c.n = 'Grêle';
	assert.equal(
		reconcileScenes([c], fx, fixtures, [scene([], 'Orage')], seen).push[0].name,
		'Grêle'
	);
});

test('brouillon, copie, mémoire supprimée, tableau neuf', () => {
	const kept = cue({ scene_id: undefined }),
		draft = cue({ br: true }),
		copy = cue({ id: 't2' }),
		first = cue({ id: 't3' }),
		lost = cue({ id: 't4', scene_id: 99 });
	const { create } = reconcileScenes(
		[first, copy, draft, kept, lost],
		fx,
		fixtures,
		[scene([])],
		new Map()
	);
	assert.equal(first.scene_id, 7);
	assert.equal(draft.scene_id, undefined, 'un brouillon n’a pas de mémoire');
	assert.equal(copy.scene_id, undefined, 'une copie n’emporte pas la mémoire');
	assert.equal(lost.sm, true, 'mémoire supprimée : sans mémoire');
	assert.deepEqual(create, [copy, kept], 'pas de mémoire recréée d’office pour lost');
});

test('un tableau délié par une annulation retrouve sa mémoire', () => {
	const seen = new Map(),
		made = new Map(),
		c = cue();
	reconcileScenes([c], fx, fixtures, [scene([])], seen, made);
	delete c.scene_id; // ⌘Z jusqu'avant la création
	const { create } = reconcileScenes([c], fx, fixtures, [scene([])], seen, made);
	assert.deepEqual(create, []);
	assert.equal(c.scene_id, 7);
});

// Un PAR LED à 3 canaux, sans `dimmer` : le niveau est porté par les couleurs.
const fx3 = [{ id: 2, t: 'led', fixture_id: 30 }];
const rgb3 = [
	{
		id: 30,
		name: 'Led',
		device_id: 1,
		base_channel: 20,
		roles: { red: 0, green: 1, blue: 2 },
		category: null
	}
];
const patch3 = new Map(rgb3.map((p) => [p.id, p]));

test('PAR LED sans dimmer : valeur = couleur × niveau', () => {
	const ch = channels(cue({ lv: { 2: 50 }, co: { 2: '#ff8000' } }), fx3, patch3);
	assert.deepEqual(
		[...ch],
		[
			['1:20', 128],
			['1:21', 64],
			['1:22', 0]
		]
	);
});

test('PAR LED sans dimmer : niveau = le plus fort des trois, couleur divisée par lui', () => {
	const c = cue({ lv: {}, co: {} });
	reconcileScenes([c], fx3, rgb3, [scene([e(20, 0), e(21, 51), e(22, 102)])], new Map());
	assert.equal(c.lv[2], 40);
	assert.equal(c.co[2], '#0080ff');
	const off = cue({ lv: { 2: 50 }, co: { 2: '#ff8000' } });
	reconcileScenes([off], fx3, rgb3, [scene([e(20, 0), e(21, 0), e(22, 0)])], new Map());
	assert.equal(off.lv[2], 0);
	assert.equal(off.co[2], '#ff8000', 'tout éteint : la couleur reste');
});

test('PAR LED sans dimmer : chaque mémoire fait l’aller-retour sans bouger', () => {
	for (let m = 1; m <= 255; m++)
		for (let v = 0; v <= m; v++) {
			const c = cue({ lv: {}, co: {} }),
				seen = new Map(),
				s = scene([e(20, m), e(21, v), e(22, m - v)]);
			reconcileScenes([c], fx3, rgb3, [s], seen);
			const got = [...channels(c, fx3, patch3).values()];
			assert.deepEqual(got, [m, v, m - v], `mémoire ${m}/${v}/${m - v} → ${c.lv[2]} % ${c.co[2]}`);
			assert.deepEqual(reconcileScenes([c], fx3, rgb3, [s], seen).push, []);
		}
});

test('ancien PAR LED à 4 canaux : la mémoire passe à R, V, B × intensité', () => {
	const out = dropDimmer(
		[e(1, 9), e(10, 128), e(11, 255), e(12, 128), e(13, 0), e(10, 5, 2)],
		1,
		10
	);
	assert.deepEqual(out, [e(1, 9), e(10, 5, 2), e(10, 128), e(11, 64), e(12, 0)]);
	assert.equal(dropDimmer([e(1, 9)], 1, 10), null, 'mémoire sans ce projecteur : intacte');
	assert.deepEqual(
		dropDimmer([e(11, 255)], 1, 10),
		[e(10, 0), e(11, 0), e(12, 0)],
		'intensité absente : 0'
	);
});

test('le curseur d’une guirlande garde les écarts entre ampoules', () => {
	assert.deepEqual(scaleAll([80, 40, 0], 40), [40, 20, 0]);
	assert.deepEqual(scaleAll([80, 40, 0], 100), [100, 50, 0]);
	assert.deepEqual(scaleAll([0, 0], 30), [30, 30]);
});
