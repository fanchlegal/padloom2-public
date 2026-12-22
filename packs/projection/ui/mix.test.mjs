// node --test packs/projection/ui/mix.test.mjs

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { loudness, startAt } from './mix.ts';

test('le son suit le fondu : l’une baisse quand l’autre monte', () => {
	assert.deepEqual(loudness([1, 0]), [1, 0]);
	assert.deepEqual(loudness([1, 0.25]), [0.75, 0.25]);
	assert.deepEqual(loudness([1, 1]), [0, 1]);
});

test('un geste pendant un fondu part de ce qu’on entend, sans dépasser 1', () => {
	assert.deepEqual(loudness([1, 0.5, 0]), [0.5, 0.5, 0]);
	assert.deepEqual(loudness([1, 0.5, 0.5]), [0.25, 0.25, 0.5]);
	assert.deepEqual(loudness([]), []);
});

test('une vidéo qui vient d’être lancée part de son début, une vidéo retrouvée reprend', () => {
	assert.equal(startAt(0.3), 0);
	assert.equal(startAt(42.5), 42.5);
});
