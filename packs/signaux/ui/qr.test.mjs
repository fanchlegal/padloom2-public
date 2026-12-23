// node --test packs/signaux/ui/qr.test.mjs

import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { test } from 'node:test';
import { onlyHere } from './address.ts';
import { qr } from './qr.ts';

const print = (cells) =>
	createHash('sha256')
		.update(cells.map((row) => row.map(Number).join('')).join('\n'))
		.digest('hex')
		.slice(0, 16);

const url = 'http://192.168.1.20:8000/p/signaux?projet=2&poste=';

// Des codes relus un par un par le lecteur de macOS (Vision). Si l'un change, le relire avant de
// changer son empreinte : un QR code faux a l'air d'un vrai.
for (const [what, text, size, expected] of [
	['un poste', url + 'Cour', 33, '0ec99a3507521edd'],
	['un nom accentué', url + encodeURIComponent('Entrée côté jardin'), 37, '795a6f22d7b21432'],
	['plusieurs blocs, et le numéro de version', url + 'x'.repeat(400), 73, 'bbcec417c84d5c1e'],
	['le plus grand', url + 'x'.repeat(2953 - url.length), 177, 'f54b7f6fafc96bdc']
]) {
	test(`QR code : ${what}`, () => {
		const cells = qr(text);
		assert.equal(cells.length, size);
		assert.equal(print(cells), expected);
	});
}

test('un texte trop long ne donne pas de code', () => assert.equal(qr('x'.repeat(2954)), null));

test('une adresse qui ne mène qu’à cet ordinateur se reconnaît', () => {
	for (const host of ['localhost', 'padloom.localhost', '127.0.0.1', '[::1]', '0.0.0.0'])
		assert.ok(onlyHere(host), host);
	for (const host of ['192.168.1.20', 'mac-mini.local', 'regie.example.com', 'localhost.fr'])
		assert.ok(!onlyHere(host), host);
});
