import type { Fixture, PatchAlert } from '../../types';

export interface PatchRow {
	fixture: Fixture;
	device: string;
	first: number;
	last: number;
	/** Rôles dans l'ordre des canaux, avec leur canal réel. */
	roles: { role: string; channel: number }[];
	/** Ce que `patch.py` dit de ce projecteur. */
	alerts: PatchAlert[];
}

/** La feuille d'accroche : par périphérique, puis par adresse. */
export function patchRows(
	fixtures: Fixture[],
	alerts: PatchAlert[],
	deviceName: (deviceId: number) => string
): PatchRow[] {
	const rows = fixtures.map((fixture): PatchRow => {
		const roles = Object.entries(fixture.roles)
			.map(([role, offset]) => ({ role, channel: fixture.base_channel + offset }))
			.sort((a, b) => a.channel - b.channel);
		return {
			fixture,
			device: deviceName(fixture.device_id),
			first: fixture.base_channel,
			last: roles.at(-1)?.channel ?? fixture.base_channel,
			roles,
			alerts: alerts.filter((a) => a.projecteurs.includes(fixture.id))
		};
	});
	return rows.sort(
		(a, b) =>
			a.device.localeCompare(b.device, 'fr', { numeric: true }) ||
			a.fixture.device_id - b.fixture.device_id ||
			a.first - b.first ||
			a.fixture.name.localeCompare(b.fixture.name, 'fr', { numeric: true })
	);
}

export const span = (first: number, last: number) =>
	first === last ? `${first}` : `${first} à ${last}`;

/** « 10 dimmer · 11 red ». Une guirlande a un rôle par couleur et par ampoule : au-delà de 32, le
 *  début et la fin, sinon elle remplirait plus d'une page à elle seule. */
export function roleList(roles: PatchRow['roles']): string {
	const text = roles.map((r) => `${r.channel}\u00a0${r.role}`);
	if (text.length > 32) text.splice(6, text.length - 9, '…');
	return text.join(' · ') || 'aucun rôle';
}
