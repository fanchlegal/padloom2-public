// node --test packs/projection/ui/keystone.test.mjs

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { STRAIGHT, moveCorner, readQuad, transform } from './keystone.ts';

/** Ce que le navigateur fait d'un point avec cette transformation. */
function apply(css, x, y) {
	const m = css.slice('matrix3d('.length, -1).split(',').map(Number);
	const w = m[3] * x + m[7] * y + m[15];
	return [(m[0] * x + m[4] * y + m[12]) / w, (m[1] * x + m[5] * y + m[13]) / w];
}

const near = (got, want, tolerance = 0.01) =>
	got.forEach((n, i) => assert.ok(Math.abs(n - want[i]) < tolerance, `${got} au lieu de ${want}`));

const SKEWED = [
	[0.1, 0.05],
	[0.93, 0.12],
	[1, 0.98],
	[0.02, 0.85]
];

test('les quatre coins de l’image arrivent où on les a mis', () => {
	for (const [width, height] of [
		[1920, 1080],
		[1024, 768],
		[3840, 2160]
	]) {
		const css = transform(SKEWED, width, height);
		STRAIGHT.forEach(([x, y], i) =>
			near(apply(css, x * width, y * height), [SKEWED[i][0] * width, SKEWED[i][1] * height])
		);
	}
});

test('une droite reste droite : le centre est à la croisée des diagonales', () => {
	const css = transform(
		[
			[0.25, 0],
			[0.75, 0],
			[1, 1],
			[0, 1]
		],
		1000,
		1000
	);
	// Le milieu remonte vers le petit côté, comme une route vue en perspective.
	near(apply(css, 500, 500), [500, 1000 / 3]);
});

test('image droite : aucune transformation', () => {
	assert.equal(transform(STRAIGHT, 1920, 1080), 'none');
});

test('un rectangle plus petit est une simple réduction', () => {
	const css = transform(
		[
			[0.1, 0.1],
			[0.9, 0.1],
			[0.9, 0.9],
			[0.1, 0.9]
		],
		1000,
		500
	);
	near(apply(css, 500, 250), [500, 250]);
	near(apply(css, 250, 125), [300, 150]);
});

test('un coin ne sort pas de l’écran', () => {
	assert.deepEqual(moveCorner(SKEWED, 0, [-3, 0.2])[0], [0, 0.2]);
	assert.deepEqual(moveCorner(SKEWED, 2, [0.9, 7])[2], [0.9, 1]);
});

test('coins croisés, creux ou écrasés : rien ne bouge', () => {
	assert.equal(moveCorner(STRAIGHT, 0, [1, 0.5]), STRAIGHT); // passé de l'autre côté
	assert.equal(moveCorner(STRAIGHT, 0, [0.6, 0.6]), STRAIGHT); // un creux
	assert.equal(moveCorner(STRAIGHT, 0, [0.5, 0.5]), STRAIGHT); // trois coins alignés
	assert.equal(moveCorner(STRAIGHT, 1, [0, 0]), STRAIGHT); // deux coins confondus
	assert.notEqual(moveCorner(STRAIGHT, 0, [0.4, 0.4]), STRAIGHT);
	let quad = moveCorner(STRAIGHT, 2, [1, 0.03]);
	quad = moveCorner(quad, 3, [0, 0.03]);
	assert.equal(moveCorner(quad, 3, [0, 0.005]), quad); // une image sans hauteur
});

test('un calage relu abîmé donne l’image droite', () => {
	assert.deepEqual(readQuad(JSON.parse(JSON.stringify(SKEWED))), SKEWED);
	const crossed = [SKEWED[1], SKEWED[0], SKEWED[2], SKEWED[3]];
	const outside = [[-1, 0], ...STRAIGHT.slice(1)];
	const holed = [[null, 0], ...STRAIGHT.slice(1)];
	for (const bad of [null, undefined, 3, 'x', {}, [], [[0, 0]], crossed, outside, holed])
		assert.equal(readQuad(bad), STRAIGHT);
});
