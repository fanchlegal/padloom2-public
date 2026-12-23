// Le patch du projet padloom2 vu du simulateur : ses fixtures, ses univers DMX et ses mémoires,
// relus toutes les deux secondes ; la liaison de chaque projecteur à sa fixture et de chaque
// tableau gardé à sa mémoire. Passe par les routes génériques `/api/entities/…` et
// `/api/devices`, comme n'importe quel client : le pack n'importe pas le pack `dmx`.

import { request } from '$lib/api';
import type { Device } from '$lib/types';
import { T } from '../engine/catalog';
import type { Cue, Fixture, FixtureKind } from '../engine/types';
import type { Editor } from './editor.svelte';
import {
	bulbsOf,
	freeAddress,
	GARLAND,
	garlandRoles,
	isGarland,
	kindOf,
	placeAt,
	lights,
	type Light,
	oldLeds,
	reconcile,
	retypeRoles,
	rolesFor,
	type PatchFixture,
	type Seen
} from './patch';
import { pose, rewrite, usedKeys, type Room } from './rooms';
import {
	channels,
	dropDimmer,
	reconcileScenes,
	toEntries,
	type PatchScene,
	type SeenScenes
} from './scenes';

const EVERY_MS = 2000;
const DMX_KINDS = ['dmx_artnet', 'dmx_usb'];

const data = (p: PatchFixture) => ({
	device_id: p.device_id,
	base_channel: p.base_channel,
	roles: p.roles,
	category: p.category
});

export class Patch {
	/** `null` tant que rien n'a été lu. */
	fixtures = $state<PatchFixture[] | null>(null);
	devices = $state<Device[]>([]);
	scenes = $state<PatchScene[]>([]);
	error = $state('');

	private seen: Seen = new Map();
	private seenScenes: SeenScenes = new Map();
	private made = new Map<string, number>();
	private busy = false;

	constructor(
		private ed: Editor,
		private pid: () => number | null
	) {}

	/** Relit le patch toutes les deux secondes tant que la page est visible ; rend l'arrêt. */
	start(): () => void {
		const tick = () => document.hidden || this.sync();
		tick();
		const t = setInterval(tick, EVERY_MS);
		window.addEventListener('focus', tick);
		return () => {
			clearInterval(t);
			window.removeEventListener('focus', tick);
		};
	}

	byId(id: number | null | undefined): PatchFixture | undefined {
		return this.fixtures?.find((p) => p.id === id);
	}

	/** Les fixtures du projet qu'aucun projecteur ni aucune guirlande ne montre. */
	get unplaced(): PatchFixture[] {
		const used = new Set(this.ed.P ? lights(this.ed.P).map((f) => f.fixture_id) : []);
		return (this.fixtures ?? []).filter((p) => !used.has(p.id));
	}

	/** Les projecteurs et guirlandes du simulateur qui n'ont pas de fixture dans le projet. */
	get loose(): Light[] {
		return this.ed.P ? lights(this.ed.P).filter((f) => f.fixture_id == null) : [];
	}

	/** Univers où accrocher un projecteur neuf : celui du projecteur choisi, sinon le premier. */
	deviceFor(f?: Light): number | null {
		return this.byId(f?.fixture_id)?.device_id ?? this.devices[0]?.id ?? null;
	}

	async sync(): Promise<void> {
		const pid = this.pid();
		if (this.busy || !pid || !this.ed.P) return;
		this.busy = true;
		try {
			const [list, devices, scenes] = await Promise.all([
				request<PatchFixture[]>(`/api/entities/fixture?project_id=${pid}`),
				request<Device[]>(`/api/devices?project_id=${pid}`),
				request<PatchScene[]>(`/api/entities/scene?project_id=${pid}`)
			]);
			// Le projet a changé pendant la lecture : cette liste n'est pas la sienne.
			if (pid !== this.pid()) return;
			await this.dropOldDimmers(list, scenes);
			const P = this.ed.P,
				push = reconcile(lights(P), list, this.seen),
				mem = reconcileScenes(P.cues, lights(P), list, scenes, this.seenScenes, this.made);
			this.fixtures = list;
			this.devices = devices.filter((d) => DMX_KINDS.includes(d.kind));
			this.scenes = scenes;
			for (const p of push) await this.write(p);
			// Le nombre d'ampoules fait foi pour les rôles d'une guirlande (réécrits à la même
			// adresse de départ) : ici plutôt qu'à chaque cran du curseur *Ampoules*.
			for (const g of P.gu) {
				const p = list.find((q) => q.id === g.fixture_id);
				if (p && bulbsOf(p.roles) !== g.nb) {
					p.roles = garlandRoles(g.nb);
					await this.write({ ...p, name: g.n, base_channel: g.ad });
				}
			}
			for (const s of mem.push)
				await request(`/api/entities/scene/${s.id}`, {
					method: 'PATCH',
					body: JSON.stringify({ name: s.name, data: { entries: s.entries } })
				});
			// Sans projecteur au patch, une mémoire n'aurait rien à retenir : on n'en crée pas.
			if (lights(P).some((f) => f.fixture_id != null))
				for (const c of mem.create) {
					if (P !== this.ed.P) break;
					await this.createScene(pid, c, list);
				}
			this.error = '';
		} catch (e) {
			this.error = (e as Error).message;
		} finally {
			this.busy = false;
			// Un autre projet s'est ouvert pendant la lecture : lire le sien sans attendre.
			if (pid !== this.pid()) void this.sync();
		}
	}

	private async write(p: PatchFixture): Promise<void> {
		await request(`/api/entities/fixture/${p.id}`, {
			method: 'PATCH',
			body: JSON.stringify({ name: p.name, data: data(p) })
		});
	}

	/** Ramène à R, V, B les PAR LED que le simulateur a créés avec l'ancien défaut à 4 canaux :
	 * d'abord leurs canaux dans chaque mémoire, puis leurs rôles. `list` et `scenes` sont mis à
	 * jour sur place, pour que la réconciliation qui suit lise le nouvel état. */
	private async dropOldDimmers(list: PatchFixture[], scenes: PatchScene[]): Promise<void> {
		for (const p of oldLeds(this.ed.P.fx, list)) {
			for (const s of scenes) {
				const entries = dropDimmer(s.entries, p.device_id, p.base_channel);
				if (!entries) continue;
				await request(`/api/entities/scene/${s.id}`, {
					method: 'PATCH',
					body: JSON.stringify({ name: s.name, data: { entries } })
				});
				s.entries = entries;
				this.seenScenes.delete(s.id); // relue comme neuve : elle fait foi
			}
			p.roles = rolesFor('led');
			await this.write(p);
		}
	}

	/** Crée la mémoire d'un tableau gardé, à ses niveaux. */
	private async createScene(pid: number, c: Cue, list: PatchFixture[]): Promise<void> {
		const ch = channels(c, lights(this.ed.P), new Map(list.map((p) => [p.id, p])));
		const r = await request<{ id: number }>('/api/entities/scene', {
			method: 'POST',
			body: JSON.stringify({ name: c.n, project_id: pid, data: { entries: toEntries(ch) } })
		});
		c.scene_id = r.id;
		this.made.set(c.id, r.id);
		this.seenScenes.set(r.id, { n: c.n, ch });
	}

	/** La mémoire d'un tableau, s'il en a une. */
	sceneOf(c: Cue): PatchScene | undefined {
		return this.scenes.find((s) => s.id === c.scene_id);
	}

	/** Crée la fixture d'un projecteur sur l'univers `device` ; rend son id, ou `null` (et dit
	 * pourquoi) si le projet n'a pas d'univers DMX ou si padloom2 refuse. */
	async create(
		n: string,
		t: FixtureKind,
		ad: number,
		device: number | null,
		roles = rolesFor(t),
		category = T[t].n
	): Promise<number | null> {
		const pid = this.pid();
		if (!pid || device == null) {
			this.error = 'Aucun univers DMX dans ce projet : déclare-en un dans Périphériques.';
			return null;
		}
		try {
			const r = await request<{ id: number }>('/api/entities/fixture', {
				method: 'POST',
				body: JSON.stringify({
					name: n,
					project_id: pid,
					data: { device_id: device, base_channel: ad, roles, category }
				})
			});
			this.seen.set(r.id, { n, ad });
			return r.id;
		} catch (e) {
			this.error = (e as Error).message;
			return null;
		}
	}

	/** Un projecteur neuf, avec sa fixture. */
	async add(t: FixtureKind): Promise<void> {
		const P = this.ed.P,
			device = this.deviceFor(this.ed.F),
			ad = device == null ? this.ed.free() : this.free(device),
			id = this.ed.P.fx.reduce((m, f) => Math.max(m, f.id), 0) + 1,
			// Sans univers DMX, on conçoit quand même : le projecteur reste *hors patch*.
			fid = device == null ? null : await this.create(T[t].n + ' ' + id, t, ad, device);
		if (P !== this.ed.P) return;
		this.ed.addFixture(t);
		const f = this.ed.F!;
		f.ad = ad;
		f.fixture_id = fid;
		this.ed.commit();
	}

	/** La fixture d'une guirlande : 3 canaux par ampoule (`garlandRoles`). */
	createGarland(n: string, nb: number, ad: number, device: number | null): Promise<number | null> {
		return this.create(n, 'led', ad, device, garlandRoles(nb), GARLAND);
	}

	/** Une guirlande neuve, avec sa fixture au premier canal libre. */
	async addGarland(): Promise<void> {
		const P = this.ed.P,
			nb = 12,
			n = 'Guirlande ' + this.ed.garlandId(),
			device = this.deviceFor(),
			ad = device == null ? this.ed.free() : this.free(device),
			fid = device == null ? null : await this.createGarland(n, nb, ad, device);
		if (P !== this.ed.P) return;
		const g = this.ed.addGarland(nb, n);
		g.ad = ad;
		g.fixture_id = fid;
		this.ed.commit();
	}

	/** Met au patch les projecteurs qui n'y sont pas, à leur adresse, puis les guirlandes, à
	 * la leur si elle est libre (sinon au premier canal libre). */
	async adopt(fx: Light[]): Promise<void> {
		const device = this.deviceFor(),
			list = [...(this.fixtures ?? [])];
		for (const f of [...fx].sort((a, b) => +isGarland(a) - +isGarland(b))) {
			let fid: number | null;
			if (isGarland(f)) {
				if (device != null) f.ad = placeAt(list, device, f.ad, 3 * f.nb);
				fid = await this.createGarland(f.n, f.nb, f.ad, device);
			} else fid = await this.create(f.n, f.t, f.ad, device);
			if (fid == null) break;
			f.fixture_id = fid;
			const roles = isGarland(f) ? garlandRoles(f.nb) : rolesFor(f.t);
			list.push({
				id: fid,
				name: f.n,
				device_id: device!,
				base_channel: f.ad,
				roles,
				category: null
			});
		}
		this.ed.commit();
	}

	/** Accroche au-dessus du plateau une fixture du projet que le simulateur ne montre pas ; une
	 * fixture aux rôles de guirlande (`red_1`…) redevient une guirlande. */
	place(p: PatchFixture): void {
		const nb = bulbsOf(p.roles);
		if (nb) {
			const g = this.ed.addGarland(nb, p.name);
			Object.assign(g, { ad: p.base_channel, fixture_id: p.id });
			this.seen.set(p.id, { n: p.name, ad: p.base_channel });
			this.ed.commit();
			return;
		}
		const t = kindOf(p.roles);
		this.ed.addFixture(t);
		const f = this.ed.F!,
			x = -3 + ((f.id - 1) % 7);
		Object.assign(f, { n: p.name, ad: p.base_channel, fixture_id: p.id, x, tx: x });
		this.seen.set(p.id, { n: p.name, ad: p.base_channel });
		this.ed.commit();
	}

	/** Changer le type change les rôles, sauf ceux d'un autre mode DMX réglés dans padloom2. */
	async retype(f: Fixture, from: FixtureKind): Promise<void> {
		const p = this.byId(f.fixture_id),
			roles = p && retypeRoles(from, f.t, p.roles);
		if (!p || !roles) return;
		const category = p.category === T[from].n ? T[f.t].n : p.category;
		await this.guard(() => this.write({ ...p, roles, category }));
	}

	/** Change l'univers d'un projecteur ou d'une guirlande. */
	async move(f: Light, device: number): Promise<void> {
		const p = this.byId(f.fixture_id);
		if (p) await this.guard(() => this.write({ ...p, device_id: device }));
	}

	free(device: number): number {
		return freeAddress(this.fixtures ?? [], device, this.ed.P.fx, this.ed.P.gu);
	}

	/**
	 * Pose une salle dans le spectacle ouvert (SIMU-07) : le spectacle prend une copie de sa
	 * fiche. Un projecteur toujours là (même nom) garde sa fixture, à sa nouvelle adresse ; un
	 * neuf en reçoit une ; la fixture d'un projecteur qui n'est plus là est retirée du projet.
	 * Puis chaque mémoire est réécrite sur la nouvelle accroche (`rewrite`). Rend le nombre de
	 * projecteurs hors patch (pas d'univers DMX, écriture refusée).
	 */
	async poseRoom(room: Room): Promise<number> {
		while (this.busy) await new Promise((r) => setTimeout(r, 50));
		this.busy = true;
		try {
			const pid = this.pid()!,
				before = new Map((this.fixtures ?? []).map((p) => [p.id, p])),
				oldKeys = usedKeys(lights(this.ed.P), before),
				{ doc, reuse, drop } = pose(this.ed.P, room),
				device = this.deviceFor();
			let missing = 0;
			for (const f of doc.fx) {
				const roles = room.roles[f.id] ?? rolesFor(f.t),
					p = before.get(reuse.get(f.id)!);
				if (p) {
					await this.write({ ...p, name: f.n, base_channel: f.ad, roles, category: T[f.t].n });
					this.seen.set(p.id, { n: f.n, ad: f.ad });
					f.fixture_id = p.id;
					continue;
				}
				f.fixture_id = await this.create(f.n, f.t, f.ad, device, roles);
				if (f.fixture_id == null) missing++;
			}
			// Les guirlandes de la fiche (une fiche d'avant SIMU-05b n'en a pas : celles du
			// spectacle restent, avec leurs fixtures).
			if (room.gu)
				for (const g of doc.gu) {
					const p = before.get(reuse.get('g:' + g.id)!);
					if (p) {
						await this.write({
							...p,
							name: g.n,
							base_channel: g.ad,
							roles: garlandRoles(g.nb),
							category: GARLAND
						});
						this.seen.set(p.id, { n: g.n, ad: g.ad });
						g.fixture_id = p.id;
						continue;
					}
					g.fixture_id = await this.createGarland(g.n, g.nb, g.ad, device);
					if (g.fixture_id == null) missing++;
				}
			for (const id of drop) {
				await request(`/api/entities/fixture/${id}`, { method: 'DELETE' });
				this.seen.delete(id);
			}
			const [list, scenes] = await Promise.all([
				request<PatchFixture[]>(`/api/entities/fixture?project_id=${pid}`),
				request<PatchScene[]>(`/api/entities/scene?project_id=${pid}`)
			]);
			const after = new Map(list.map((p) => [p.id, p]));
			for (const c of doc.cues) {
				const s = scenes.find((x) => x.id === c.scene_id);
				if (!s || c.br) continue;
				const entries = rewrite(s.entries, oldKeys, c, lights(doc), after);
				await request(`/api/entities/scene/${s.id}`, {
					method: 'PATCH',
					body: JSON.stringify({ name: c.n, data: { entries } })
				});
				this.seenScenes.delete(s.id); // relue comme neuve : elle fait foi, et vaut le tableau
			}
			this.ed.replace(doc);
			if (!missing) this.error = '';
			return missing;
		} finally {
			this.busy = false;
			await this.sync();
		}
	}

	private async guard(run: () => Promise<void>): Promise<void> {
		try {
			await run();
			this.error = '';
		} catch (e) {
			this.error = (e as Error).message;
		}
		await this.sync();
	}
}
