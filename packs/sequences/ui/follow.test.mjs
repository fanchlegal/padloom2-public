// node --test packs/sequences/ui/follow.test.mjs

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { PlayheadFollower, followScroll } from './follow.ts';

// Fenêtre de 1000 px dont 176 de noms de piste : les pistes visibles vont de 176 à 1000.
test('tête visible : on ne bouge pas', () => {
	assert.equal(followScroll(500, 0, 1000, 176), null);
});

test('tête qui sort à droite : elle repart près du bord gauche des pistes', () => {
	assert.equal(followScroll(980, 0, 1000, 176), 980 - 176 - 40);
});

test('tête revenue en arrière (boucle, saut) : on revient vers elle', () => {
	assert.equal(followScroll(176, 2000, 1000, 176), 0);
	assert.equal(followScroll(1500, 2000, 1000, 176), 1500 - 216);
});

function fakeScroller() {
	const listeners = [];
	return {
		scrollLeft: 0,
		clientWidth: 1000,
		addEventListener: (_, f) => listeners.push(f),
		removeEventListener: () => {},
		scrollBy(dx) {
			this.scrollLeft += dx;
			listeners.forEach((f) => f());
		},
		fire: () => listeners.forEach((f) => f())
	};
}

test('suit pendant la lecture, s’arrête au défilement à la main, reprend au prochain ▶', () => {
	const el = fakeScroller();
	const f = new PlayheadFollower(el);
	f.update(980, 176, true);
	assert.equal(el.scrollLeft, 764);
	el.fire(); // l'événement scroll de notre propre défilement : ne coupe pas le suivi
	f.update(1800, 176, true);
	assert.equal(el.scrollLeft, 1584);
	el.fire();
	el.scrollBy(-1000); // à la main
	f.update(3000, 176, true);
	assert.equal(el.scrollLeft, 584, 'le suivi est suspendu');
	f.update(3000, 176, false); // Stop
	f.update(200, 176, true); // ▶
	assert.equal(el.scrollLeft, 0);
});

test('à l’arrêt, rien ne bouge', () => {
	const el = fakeScroller();
	new PlayheadFollower(el).update(5000, 176, false);
	assert.equal(el.scrollLeft, 0);
});
