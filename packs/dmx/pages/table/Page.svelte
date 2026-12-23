<script lang="ts">
	import { tick } from 'svelte';
	import type { PageProps } from '$lib/pages/registry';
	import { api } from '$lib/api';
	import { projectStore } from '$lib/project-store.svelte';
	import type { Device } from '$lib/types';
	import type { Fixture } from '../../types';
	import { follow, type PastLight, type TableState } from './link';
	import { channelNames, CHANNELS, Moves, search, type Order } from './table';

	let {}: PageProps = $props();

	/** Un fader glissé envoie au plus vingt-cinq ordres par seconde. */
	const SEND_EVERY_MS = 40;
	const ROWS = Array.from({ length: CHANNELS / 16 }, (_, r) =>
		Array.from({ length: 16 }, (_, i) => r * 16 + i + 1)
	);

	let devices = $state<Device[]>([]);
	let fixtures = $state<Fixture[]>([]);
	let deviceId = $state<number | null>(null);
	let loaded = $state(false);
	let error = $state('');

	/** Index 0 = canal 1. `out` : ce qui sort ; `asked` : la position du fader. */
	let out = $state<number[]>(new Array(CHANNELS).fill(0));
	let asked = $state<number[]>(new Array(CHANNELS).fill(0));
	let held = $state<Record<string, number[]>>({});
	let general = $state(1);
	let blind = $state(false);
	let before = $state.raw<PastLight[]>([]);
	/** La dernière remise d'ici. Une fois partie de la liste, les plus anciennes restent repliées : celle qui
	 *  prendrait sa place mettrait son bouton sous un second appui. */
	let putBack = $state(0);
	let olderOpen = $state(false);
	const latest = $derived(
		putBack === 0 || before.some((l) => l.date === putBack) ? before.slice(0, 1) : []
	);
	const older = $derived(before.slice(latest.length));
	let sendError = $state('');
	let link = $state<'attente' | 'ok' | 'perdue'>('attente');
	let query = $state('');

	const names = $derived(channelNames(fixtures, deviceId));
	const shown = $derived(search(query, names));
	const mine = $derived(new Set(held[deviceId ?? ''] ?? []));

	async function refresh(projectId: number) {
		try {
			const [allDevices, patch] = await Promise.all([
				api.listDevices(projectId),
				api.listEntities<Fixture>('fixture', projectId)
			]);
			if (projectId !== projectStore.currentProjectId) return; // projet changé entre-temps
			devices = allDevices.filter((d) => d.kind.startsWith('dmx'));
			fixtures = patch;
			if (!devices.some((d) => d.id === deviceId)) deviceId = devices[0]?.id ?? null;
			error = '';
		} catch (e) {
			error = (e as Error).message;
		} finally {
			loaded = true;
		}
	}
	function reload() {
		if (projectStore.currentProjectId !== null) refresh(projectStore.currentProjectId);
	}
	$effect(reload);

	const moves = new Moves();
	let timer: ReturnType<typeof setTimeout> | undefined;
	let connection: ReturnType<typeof follow> | undefined;

	function flush(more?: Partial<Order>) {
		clearTimeout(timer);
		timer = undefined;
		const order = moves.take(more);
		if (order) connection?.send(order);
	}

	function move(channel: number, value: number) {
		asked[channel - 1] = value;
		moves.move(channel, value);
		timer ??= setTimeout(() => flush(), SEND_EVERY_MS);
	}

	/** La valeur du fader au moment où on le saisit. Le navigateur annule le geste quand il en fait un
	 *  défilement de la page : le fader y revient. */
	let grabbed = 0;

	function receive(s: TableState) {
		moves.confirm(s.recu);
		// Case par case : seules celles qui changent sont redessinées.
		for (let i = 0; i < CHANNELS; i++) {
			if (out[i] !== s.sortie[i]) out[i] = s.sortie[i];
			if (asked[i] !== s.demande[i] && !moves.pending(i + 1)) asked[i] = s.demande[i];
		}
		held = s.tenus;
		general = s.general;
		blind = s.aveugle;
		before = s.avant;
		sendError = s.erreur;
		link = 'ok';
	}

	$effect(() => {
		if (deviceId === null) return;
		link = 'attente';
		connection = follow(deviceId, receive, () => {
			moves.forget();
			putBack = 0;
			link = 'perdue';
		});
		return () => {
			flush(); // le dernier geste d'un fader lâché en quittant la page
			moves.forget();
			connection?.stop();
			connection = undefined;
		};
	});

	/** Le fader de ce canal, au milieu de ses voisins, prêt pour les flèches. */
	async function goTo(channel: number | undefined) {
		if (channel === undefined) return;
		query = '';
		await tick();
		const fader = document.getElementById(`canal-${channel}`);
		fader?.scrollIntoView({ block: 'center' });
		fader?.focus({ preventScroll: true });
	}

	const percent = (level: number) => `${Math.round(level * 100)} %`;
	const when = (light: PastLight) =>
		new Date(light.date * 1000).toLocaleString('fr-FR', {
			weekday: 'long',
			day: 'numeric',
			month: 'long',
			hour: '2-digit',
			minute: '2-digit'
		});

	function remettre(light: PastLight) {
		putBack = light.date;
		olderOpen = false;
		flush({ remettre: light.date });
	}

	function discard() {
		const question =
			before.length > 1
				? `Écarter ces ${before.length} lumières ? On ne pourra plus les remettre.`
				: 'Écarter cette lumière ? On ne pourra plus la remettre.';
		if (confirm(question)) flush({ ecarter: true });
	}

	const count = (n: number) => `${n} ${n > 1 ? 'canaux changés' : 'canal changé'}`;
</script>

<svelte:head>
	<title>Table lumière — padloom2</title>
</svelte:head>

<!-- Le patch a pu changer sur une autre page, ou un autre écran. -->
<svelte:window onfocus={reload} />

{#snippet past(light: PastLight)}
	<div class="past">
		<span>
			<strong>{when(light)}</strong>
			{light.canaux}
			{light.canaux > 1 ? 'canaux allumés' : 'canal allumé'}, général à {percent(light.general)}
		</span>
		<button
			type="button"
			class="btn btn-primary"
			disabled={link !== 'ok'}
			onclick={() => remettre(light)}
			aria-label="Remettre cette lumière, {when(light)}">Remettre cette lumière</button
		>
	</div>
{/snippet}

<div class="page">
	<div class="page-header">
		<div>
			<div class="eyebrow">Déclarer</div>
			<h1>Table lumière</h1>
		</div>
	</div>

	{#if error}<div class="banner error" role="alert">{error}</div>{/if}

	{#if deviceId === null}
		{#if loaded && !error}
			<p class="empty-hint">
				Aucun périphérique DMX dans ce projet. <a href="/devices">Ajoute-en un</a>, puis reviens
				ici.
			</p>
		{/if}
	{:else}
		<div class="bar">
			<select bind:value={deviceId} aria-label="Périphérique DMX">
				{#each devices as d (d.id)}
					{@const n = held[d.id]?.length ?? 0}
					<option value={d.id}>{d.name}{n ? ` (${count(n)})` : ''}</option>
				{/each}
			</select>
			<div class="search-field">
				<input
					type="search"
					placeholder="Canal ou projecteur…"
					aria-label="Chercher un canal ou un projecteur, Entrée pour aller à son fader"
					bind:value={query}
					onkeydown={(e) => e.key === 'Enter' && goTo(shown[0])}
				/>
			</div>
			<button
				type="button"
				class="btn btn-primary"
				disabled={link !== 'ok' || mine.size === 0}
				onclick={() => flush({ rendre: true })}
				>Rendre la lumière d'avant{mine.size ? ` (${mine.size})` : ''}</button
			>
		</div>

		{#if link === 'perdue'}
			<div class="banner error" role="alert">
				Liaison perdue avec padloom2. Les faders sont bloqués jusqu'à son retour.
			</div>
		{/if}
		{#if sendError}<div class="banner error" role="alert">{sendError}</div>{/if}
		{#if before.length}
			<section class="before" aria-label="Lumière d'avant le redémarrage">
				{#each latest as light (light.date)}
					<p>
						<strong>Le serveur a redémarré.</strong> Il n'a rien renvoyé aux projecteurs. Voici ce qui
						sortait avant l'arrêt :
					</p>
					{@render past(light)}
				{:else}
					<p><strong>Lumière remise.</strong></p>
				{/each}
				{#if older.length}
					<details bind:open={olderOpen}>
						<summary>D'avant un arrêt plus ancien ({older.length})</summary>
						{#each older as light (light.date)}{@render past(light)}{/each}
					</details>
				{/if}
				<button type="button" class="btn btn-secondary" disabled={link !== 'ok'} onclick={discard}
					>Écarter</button
				>
			</section>
		{/if}
		{#if general < 1}
			<div class="banner warn" role="status">
				Général à {percent(general)} : la lumière sort plus bas que les faders.
			</div>
		{/if}
		{#if blind}
			<div class="banner warn" role="status">
				Mode aveugle en cours. Cette page n'en tient pas compte : ce que tu bouges ici sort
				vraiment.
			</div>
		{/if}

		<p class="hint">
			Un fader agit tout de suite, et sa valeur reste quand tu quittes la page. <strong
				>Rendre la lumière d'avant</strong
			> remet les canaux changés ici, sauf ceux qu'un pad, un fader ou une mémoire a repris depuis. Rien
			de ce que tu fais ici n'entre dans une mémoire.
		</p>

		<!-- Hors du parcours au clavier : 512 arrêts avant le premier fader. Le champ de recherche y
		     mène, et chaque fader dit la même valeur. -->
		<div class="map" role="group" aria-label="Ce qui sort sur les 512 canaux">
			{#each ROWS as row (row[0])}
				<div class="row">
					<span class="first">{row[0]}</span>
					{#each row as c (c)}
						<button
							type="button"
							tabindex="-1"
							class:patched={names[c - 1] !== ''}
							class:mine={mine.has(c)}
							class:on={out[c - 1] > 0}
							style:--level="{Math.round((out[c - 1] / 255) * 100)}%"
							title="Canal {c}{names[c - 1] && ` · ${names[c - 1]}`}"
							onclick={() => goTo(c)}>{out[c - 1]}</button
						>
					{/each}
				</div>
			{/each}
		</div>

		<div class="faders">
			{#each shown as c (c)}
				{@const lowered = asked[c - 1] !== out[c - 1]}
				<div class="fader" class:mine={mine.has(c)}>
					<div class="line">
						<span class="number">{c}</span>
						<span class="name" title={names[c - 1]}>{names[c - 1]}</span>
						{#if lowered}<span class="asked">fader {asked[c - 1]}</span>{/if}
						<span class="value" class:lowered>{out[c - 1]}</span>
					</div>
					<input
						type="range"
						id="canal-{c}"
						min="0"
						max="255"
						value={asked[c - 1]}
						disabled={link !== 'ok'}
						aria-label="Canal {c}{names[c - 1] && `, ${names[c - 1]}`}"
						aria-valuetext={lowered ? `${asked[c - 1]}, sort à ${out[c - 1]}` : `${asked[c - 1]}`}
						onpointerdown={() => (grabbed = asked[c - 1])}
						onpointercancel={() => move(c, grabbed)}
						oninput={(e) => move(c, e.currentTarget.valueAsNumber)}
					/>
					<div class="output"><div style:transform="scaleX({out[c - 1] / 255})"></div></div>
				</div>
			{/each}
		</div>
		{#if shown.length === 0}<p class="empty-hint">Aucun canal pour « {query} ».</p>{/if}
	{/if}
</div>

<style>
	.bar {
		position: sticky;
		top: 0;
		z-index: 1;
		display: flex;
		flex-wrap: wrap;
		gap: 10px;
		align-items: center;
		padding: 10px 0;
		margin-bottom: 10px;
		background: var(--bg);
	}
	select {
		max-width: 100%;
		padding: 8px 12px;
		border-radius: 999px;
		border: 1px solid var(--border-visible);
		background: var(--surface-2);
		color: var(--text-primary);
		font-size: 13px;
	}
	.before {
		display: grid;
		gap: 10px;
		justify-items: start;
		margin-bottom: 16px;
		padding: 14px 16px;
		border: 1px solid var(--orange);
		border-radius: 10px;
		background: var(--surface-1);
		font-size: 13px;
		line-height: 1.5;
	}
	.before p {
		margin: 0;
	}
	.before details {
		width: 100%;
	}
	.past {
		display: flex;
		flex-wrap: wrap;
		gap: 8px 14px;
		align-items: center;
		justify-content: space-between;
		width: 100%;
		padding: 4px 0;
	}
	.past strong {
		display: block;
	}
	.hint {
		max-width: 760px;
		margin: 0 0 18px;
		font-size: 12.5px;
		line-height: 1.5;
		color: var(--text-secondary);
	}

	.map {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(min(100%, 320px), 1fr));
		gap: 2px 16px;
		margin-bottom: 22px;
		font-variant-numeric: tabular-nums;
	}
	.row {
		display: grid;
		grid-template-columns: 24px repeat(16, minmax(0, 1fr));
		gap: 1px;
		align-items: center;
	}
	.first {
		font-size: 9.5px;
		color: var(--text-hint);
	}
	.row button {
		height: 22px;
		padding: 0;
		border: 0;
		border-bottom: 2px solid transparent;
		border-radius: 3px;
		background: color-mix(in srgb, var(--accent) calc(var(--level) * 0.6), var(--surface-1));
		color: var(--text-hint);
		font-size: 9.5px;
		contain: strict; /* 512 cases changent vingt fois par seconde pendant un effet */
	}
	.row button.patched {
		border-bottom-color: var(--border-visible);
	}
	.row button.on {
		color: var(--text-primary);
	}
	.row button.mine {
		border-bottom-color: var(--orange);
	}

	.faders {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(min(100%, 210px), 1fr));
		gap: 8px;
	}
	.fader {
		padding: 8px 12px 10px;
		border: 1px solid var(--border-subtle);
		border-radius: 10px;
		background: var(--surface-1);
		content-visibility: auto;
		contain-intrinsic-size: auto 72px;
	}
	.fader.mine {
		border-color: var(--orange);
	}
	.line {
		display: flex;
		align-items: baseline;
		gap: 8px;
		font-size: 12px;
		font-variant-numeric: tabular-nums;
	}
	.number {
		font-family: var(--font-mono);
		color: var(--text-hint);
	}
	.name {
		flex: 1;
		min-width: 0;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}
	.asked {
		color: var(--text-secondary);
		white-space: nowrap;
	}
	.value {
		width: 3ch;
		text-align: right;
		font-size: 14px;
		font-weight: 600;
	}
	.value.lowered {
		color: var(--orange);
	}
	/* Seul le curseur se saisit : au doigt, faire défiler la page en partant de la piste y ferait
	   sauter la valeur, et allumerait un projecteur. */
	input[type='range'] {
		appearance: none;
		display: block;
		width: 100%;
		height: 36px;
		margin: 0;
		background: linear-gradient(var(--surface-3), var(--surface-3)) center / 100% 6px no-repeat;
		pointer-events: none;
		touch-action: pan-y;
	}
	input[type='range']::-webkit-slider-thumb {
		appearance: none;
		width: 28px;
		height: 28px;
		border: 0;
		border-radius: 50%;
		background: var(--accent);
		pointer-events: auto;
		cursor: grab;
	}
	input[type='range']::-moz-range-thumb {
		width: 28px;
		height: 28px;
		border: 0;
		border-radius: 50%;
		background: var(--accent);
		pointer-events: auto;
		cursor: grab;
	}
	input[type='range']:focus-visible {
		outline: 2px solid var(--accent-hover);
		border-radius: 6px;
	}
	input[type='range']:disabled {
		opacity: 0.4;
	}
	.output {
		height: 3px;
		border-radius: 2px;
		background: var(--surface-3);
		overflow: hidden;
	}
	.output div {
		height: 100%;
		background: var(--green);
		transform-origin: left;
	}
</style>
