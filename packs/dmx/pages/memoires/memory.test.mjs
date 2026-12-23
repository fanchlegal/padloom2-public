// node --test packs/dmx/pages/memoires/memory.test.mjs

import assert from 'node:assert/strict';
import { test } from 'node:test';
import * as m from './memory.ts';

const fx = (id, base_channel, order) => ({
	id,
	name: `P${id}`,
	device_id: 1,
	base_channel,
	category: null,
	project_id: 1,
	roles: Object.fromEntries(order.split(' ').map((r, i) => [r, i]))
});
const face = fx(1, 1, 'dimmer');
const led = fx(2, 2, 'red green blue');
const rgbw = fx(3, 10, 'dimmer red green blue white strobe');
const lyre = fx(4, 20, 'dimmer pan tilt');
const string = fx(5, 30, 'red_1 green_1 blue_1 red_2 green_2 blue_2');

test('ouvrir puis enregistrer rend les mêmes canaux, même en double', () => {
	const entries = [
		{ device_id: 1, channel: 3, value: 7 },
		{ device_id: 2, channel: 1, value: 0 }
	];
	assert.deepEqual(m.toEntries(m.toValues(entries)), entries);
	assert.equal(m.toEntries(m.toValues([...entries, { ...entries[0], value: 9 }])).length, 2);
});

test('éteint et absent sont deux choses', () => {
	assert.equal(m.level(face, { '1:1': 0 }), 0);
	assert.equal(m.level(face, {}), null);
	assert.ok(m.isIn(face, { '1:1': 0 }));
	assert.ok(!m.isIn(face, { '1:2': 255 }));
	assert.equal(m.level(face, { '1:1': 1 }), 1); // presque éteint n'est pas éteint
});

test('un PAR LED sans gradateur garde sa teinte en passant par 0 et 1 %', () => {
	const hues = {};
	const start = m.setColor(led, m.setLevel(led, {}, hues, 100), hues, '#2040ff');
	assert.deepEqual(start, { '1:2': 32, '1:3': 64, '1:4': 255 });
	let v = start;
	for (const p of [40, 1, 0, 3, 100]) v = m.setLevel(led, v, hues, p);
	assert.deepEqual(v, start);
	assert.equal(m.colorOf(led, m.setLevel(led, v, hues, 0), hues), '#2040ff');
});

test('une teinte changée ailleurs remplace celle retenue', () => {
	const hues = {};
	m.setColor(led, m.setLevel(led, {}, hues, 100), hues, '#ff0000');
	const v = m.setLevel(led, { '1:2': 0, '1:3': 0, '1:4': 200 }, hues, 100);
	assert.deepEqual(v, { '1:2': 0, '1:3': 0, '1:4': 255 });
});

test('choisir une couleur garde l’intensité, éteint le blanc, laisse le stroboscope', () => {
	const before = { '1:10': 128, '1:11': 0, '1:12': 0, '1:13': 0, '1:14': 255, '1:15': 9 };
	assert.deepEqual(m.setColor(rgbw, before, {}, '#800000'), {
		...before,
		'1:11': 255,
		'1:14': 0
	});
	assert.deepEqual(m.setColor(rgbw, before, {}, '#000000'), before);
});

test('ajouter : éteint, blanc, et une lyre ne bouge pas', () => {
	assert.deepEqual(m.add(lyre, {}, {}), { '1:20': 0 });
	assert.deepEqual(m.add(led, {}, {}), { '1:2': 0, '1:3': 0, '1:4': 0 });
	const v = m.setLevel(rgbw, m.add(rgbw, {}, {}), {}, 100);
	assert.deepEqual(v, { '1:10': 255, '1:11': 255, '1:12': 255, '1:13': 255, '1:14': 0 });
	assert.deepEqual(m.remove(rgbw, { ...v, '1:1': 5 }), { '1:1': 5 });
});

test('la guirlande : l’intensité garde les couleurs de chaque ampoule', () => {
	const v = { '1:30': 200, '1:31': 0, '1:32': 0, '1:33': 0, '1:34': 100, '1:35': 0 };
	const half = m.setLevel(string, v, {}, 39);
	assert.equal(half['1:30'], 99);
	assert.equal(half['1:34'], 50);
	assert.equal(m.look(string, v).hue, 'rgb(255, 0, 0)');
	assert.ok(m.hasColor(string));
	assert.deepEqual(m.otherRoles(string), []);
});

test('la pastille ne regarde que ce que la mémoire règle', () => {
	assert.equal(m.look(rgbw, { '1:10': 255 }).hue, 'rgb(255, 212, 163)');
	assert.equal(m.look(lyre, { '1:21': 200 }).level, 0);
});

test('canaux sans projecteur', () => {
	assert.deepEqual(m.strays({ '1:1': 5, '1:400': 5, '9:1': 0 }, [face]), ['1:400', '9:1']);
});

test('changée ailleurs pendant qu’on la règle : chacun garde ses canaux', () => {
	const opened = { a: 1, b: 2, c: 3 };
	const mine = { a: 10, b: 2 }; // a changé, c retiré
	const server = { a: 1, b: 20, c: 3, d: 4 };
	assert.deepEqual(m.merge(opened, mine, server), { a: 10, b: 20, d: 4 });
	assert.ok(m.same(opened, { c: 3, b: 2, a: 1 }));
	assert.ok(!m.same(opened, mine));
});
