<script lang="ts">
	// Le menu « Salle » de la barre : poser une salle de la bibliothèque (commune à tous les
	// projets), ou ouvrir les dimensions du plateau. Avant de poser, l'image de chaque mémoire
	// jouée dans la salle qu'on quitte devient sa référence : c'est l'image à refaire.
	// La bibliothèque elle-même (ajouter, modifier, supprimer une fiche) : Déclarer → Salles.
	import { request } from '$lib/api';
	import { simuApi } from '../api';
	import type { Cue } from '../engine/types';
	import type { Editor } from './editor.svelte';
	import { sheet, slug, toBlob } from './exports';
	import type { Patch } from './patch.svelte';
	import type { Room } from './rooms';

	let {
		ed,
		patch,
		shoot,
		onstage,
		onbusy,
		onerror
	}: {
		ed: Editor;
		patch: Patch;
		shoot: (c: Cue, onp: (p: number) => void) => Promise<HTMLImageElement>;
		/** Ouvrir les dimensions du plateau dans l'inspecteur. */
		onstage: () => void;
		onbusy: (what: string) => void;
		onerror: (msg: string) => void;
	} = $props();

	type Listed = Room & { id: number; name: string };
	let rooms = $state<Listed[]>([]);
	let menu = $state<HTMLDetailsElement>();

	async function load() {
		try {
			rooms = await request<Listed[]>('/api/entities/simu_salle');
		} catch (e) {
			onerror((e as Error).message);
		}
	}

	/** L'image de chaque mémoire jouée, dans la salle qu'on quitte, devient sa référence. */
	async function keepImages() {
		await ed.flush();
		if (ed.save === 'erreur') throw new Error(ed.saveError);
		await document.fonts?.ready;
		const kept = ed.P.cues.filter((c) => !c.br),
			from = slug(ed.P.salle || 'salle precedente');
		for (const [i, c] of kept.entries()) {
			const im = await shoot(c, (q) =>
				onbusy(`Image de « ${c.n} » (${i + 1}/${kept.length}) ${Math.round(q * 100)} %`)
			);
			const blob = await toBlob(sheet(ed.P, im, c), 'image/jpeg', 0.9);
			await simuApi.saveRender(ed.pid, `${slug(c.n + '-' + c.v)}-${from}.jpg`, blob, c.id);
		}
	}

	async function pose(room: Listed) {
		menu!.open = false;
		try {
			if (!patch.fixtures) throw new Error('Le patch du projet n’est pas encore lu.');
			const names = new Set(room.fx.map((f) => f.n)),
				gone = ed.P.fx.filter((f) => !names.has(f.n) && f.fixture_id != null).map((f) => f.n);
			const msg =
				`Poser « ${room.nom} » (${room.fx.length} projecteurs) ?\n\n` +
				'Plateau et accroche deviennent ceux de la salle. Les projecteurs du même nom gardent leurs niveaux.' +
				(gone.length ? `\n\nRetirés du projet : ${gone.join(', ')}.` : '');
			if (!confirm(msg)) return;
			await keepImages();
			onbusy('Pose de la salle…');
			await simuApi.createVersion(ed.pid, `avant salle ${room.nom}`);
			if ((await patch.poseRoom($state.snapshot(room) as Room)) && patch.error)
				onerror(patch.error);
		} catch (e) {
			onerror((e as Error).message);
		} finally {
			onbusy('');
		}
	}
</script>

<svelte:window
	onpointerdown={(e) => {
		if (menu?.open && !menu.contains(e.target as Node)) menu.open = false;
	}}
	onkeydown={(e) => {
		if (e.key == 'Escape' && menu?.open) menu.open = false;
	}}
/>

<span class="lbl">Salle</span>
<details class="drop" bind:this={menu} ontoggle={() => menu?.open && load()}>
	<summary class:none={!ed.P.salle}>{ed.P.salle || 'Aucune'}</summary>
	<div class="pop">
		{#each rooms as r (r.id)}
			<button onclick={() => pose(r)}>{r.nom}<small>{r.fx.length}</small></button>
		{:else}
			<span class="empty">Aucune salle</span>
		{/each}
		<hr />
		<button
			onclick={() => {
				menu!.open = false;
				onstage();
			}}>Plateau…</button
		>
	</div>
</details>

<style>
	.lbl {
		font-size: 12px;
		color: var(--text-hint);
	}
	.drop {
		position: relative;
	}
	summary {
		list-style: none;
		cursor: pointer;
		padding: 6px 10px;
		border-radius: 8px;
		border: 1px solid var(--border-subtle);
		background: var(--surface-2);
		font-size: 14px;
		user-select: none;
	}
	summary::-webkit-details-marker {
		display: none;
	}
	summary::after {
		content: '▾';
		font-size: 9px;
		margin-left: 6px;
		opacity: 0.6;
	}
	summary.none {
		color: var(--text-hint);
	}
	.pop {
		position: absolute;
		top: calc(100% + 6px);
		left: 0;
		z-index: 20;
		min-width: 220px;
		display: flex;
		flex-direction: column;
		padding: 6px;
		border-radius: 12px;
		background: var(--surface-2);
		box-shadow: var(--shadow-raised);
	}
	.pop button {
		display: flex;
		gap: 10px;
		align-items: center;
		padding: 8px 10px;
		border: none;
		border-radius: 8px;
		background: none;
		color: var(--text-primary);
		font-size: 13px;
		text-align: left;
	}
	.pop button:hover:not(:disabled) {
		background: var(--surface-3);
	}
	small {
		margin-left: auto;
		font-family: var(--font-mono);
		font-size: 11px;
		color: var(--text-hint);
	}
	.empty {
		padding: 8px 10px;
		font-size: 13px;
		color: var(--text-hint);
	}
	hr {
		width: 100%;
		border: none;
		border-top: 1px solid var(--border-visible);
		margin: 4px 0;
	}
</style>
