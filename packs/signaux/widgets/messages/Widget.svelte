<script lang="ts">
	import type { WidgetProps } from '$lib/widgets/contract';
	import { follow, newId, type Link } from '../../ui/link';
	import {
		Arrivals,
		fate,
		forgotten,
		MESSAGES,
		wordOf,
		type Look,
		type Received,
		type Sending,
		type ThreadState
	} from '../../ui/messages';
	import { ago } from '../../ui/signal';

	// Des messages tout prêts entre deux postes. En haut, ce que disent les autres ; en bas, mes boutons.
	// Rien n'est supposé : un bouton s'allume quand le serveur a pris le message, « Vu » s'affiche quand
	// quelqu'un l'a touché en face.
	let { widget, interactive = false }: WidgetProps = $props();

	const CONFIRM_MS = 2000;
	/** Un doigt déjà en route quand le message s'affiche n'a pas pu le lire. */
	const READ_MS = 400;

	const name = $derived(String(widget.style.label ?? '').trim());
	const viewId = $derived(widget.view_id);

	let live = $state.raw<ThreadState | null>(null);
	let lost = $state(false);
	let received = $state.raw<(Received & { look: Look })[]>([]);
	let sending = $state.raw<Sending | null>(null);
	/** Le message qu'un redémarrage du serveur a effacé. */
	let erased = $state('');
	let timer: ReturnType<typeof setTimeout> | undefined;
	let link: Link | undefined;
	let arrivals = new Arrivals();
	let touched: string[] = [];

	const mine = $derived(live && !lost ? (live.moi?.message ?? '') : '');
	const outcome = $derived(live && !lost ? fate(live) : null);
	const ready = $derived(interactive && !!live && !lost);

	const fail = () => sending && (sending = { ...sending, failed: true });

	function report() {
		link?.send({
			visible: !document.hidden,
			affiche: lost ? [] : received.map((m) => m.geste),
			vu: touched
		});
	}

	function take(next: ThreadState) {
		// Page cachée : on ne garde rien, un message arrivé entre-temps n'a pas été affiché.
		if (!document.hidden) {
			if (forgotten(live, next)) erased = wordOf(live!.moi!.message);
			arrivals.note(next.autres, Date.now());
			received = next.autres.map((m) => ({ ...m, look: arrivals.look(m) }));
			touched = touched.filter((geste) => next.autres.some((m) => m.geste === geste));
			live = next;
			lost = false;
		}
		if (sending && next.moi?.geste === sending.geste) {
			clearTimeout(timer);
			sending = null;
		}
		report();
	}

	$effect(() => {
		if (!interactive || !name) return;
		link = follow<ThreadState>(
			`/ws/signaux/messages?vue=${viewId}&poste=${encodeURIComponent(name)}`,
			take,
			() => {
				lost = true;
				fail();
			}
		);
		return () => {
			link?.stop();
			link = undefined;
			clearTimeout(timer);
			live = sending = null;
			lost = false;
			received = [];
			touched = [];
			erased = '';
			arrivals = new Arrivals();
		};
	});

	function send(message: string, label: string) {
		if (!link || !ready) return;
		clearTimeout(timer);
		erased = '';
		sending = { geste: newId(), label, failed: false };
		timer = setTimeout(fail, CONFIRM_MS);
		link.send({ message, geste: sending.geste, t: link.now() });
	}

	function touch(m: Received) {
		if (lost || m.vu || arrivals.shownFor(m, Date.now()) < READ_MS) return;
		touched = [...touched, m.geste];
		report();
	}

	function visibility() {
		if (document.hidden) lost = true;
		report();
	}
</script>

<svelte:document onvisibilitychange={visibility} />

<div class="messages">
	<div class="head">
		<span class="name">{name || 'Messages'}</span>
		{#if live && !lost}
			<span class="facing" class:alerte={live.presents.length === 0}>
				{live.presents.length ? `avec ${live.presents.join(', ')}` : 'Personne en face'}
			</span>
		{/if}
	</div>

	<div class="inbox">
		{#if !name}
			<div class="tile empty">Donne un nom à ce poste</div>
		{:else if lost}
			<div class="tile empty alerte" role="alert">Liaison perdue</div>
		{:else}
			{#each received as m (m.geste)}
				<button type="button" class="tile {m.message} {m.look}" onclick={() => touch(m)}>
					<span class="word" role="status">{wordOf(m.message)}</span>
					<span class="from">
						<span class="who"><span class="de">{m.de}</span>, il y a {ago(m.depuis)}</span>
						<span class="hint">{m.look === 'vu' ? '✓ Vu' : 'Touche : vu'}</span>
					</span>
				</button>
			{:else}
				<div class="tile empty">{interactive && !live ? 'Connexion…' : 'Aucun message'}</div>
			{/each}
		{/if}
	</div>

	<div class="mine" role="status">
		{#if sending?.failed}
			<span class="failed">« {sending.label} » n’est pas parti</span>
		{:else if erased && !lost}
			<span class="failed">padloom2 a redémarré : renvoie « {erased} »</span>
		{:else if mine && outcome}
			<span class="outcome {outcome.tone}">{outcome.text}</span>
			<span class="age" aria-hidden="true">envoyé il y a {ago(live!.moi!.depuis)}</span>
			<button type="button" class="withdraw" onclick={() => send('', 'Retirer')}>Retirer</button>
		{/if}
	</div>

	<div class="buttons">
		{#each MESSAGES as { id, text } (id)}
			<button
				type="button"
				class={id}
				class:on={mine === id}
				aria-pressed={mine === id}
				disabled={!ready}
				onclick={() => send(id, text)}>{text}</button
			>
		{/each}
	</div>
</div>

<style>
	.messages {
		container: messages / size;
		width: 100%;
		height: 100%;
		display: flex;
		flex-direction: column;
		gap: 5px;
		overflow: hidden;
		padding: 8px 10px;
		border: 1px solid var(--border-subtle);
		border-radius: 8px;
		background: var(--surface-1);
		user-select: none;
		-webkit-user-select: none;
	}
	button {
		min-width: 0;
		border: 1px solid var(--border-visible);
		border-radius: 6px;
		background: var(--surface-2);
		color: var(--text-primary);
		font-weight: 600;
		touch-action: manipulation;
	}
	button:disabled {
		opacity: 0.5;
		cursor: default;
	}

	/* Une couleur par message, toujours avec son mot. */
	.pret {
		--hue: #16a34a;
	}
	.attends {
		--hue: #d97706;
	}
	.probleme {
		--hue: #ef4444;
	}
	.retard {
		--hue: #0ea5e9;
	}

	.head {
		flex-shrink: 0;
		display: flex;
		justify-content: space-between;
		gap: 8px;
		font-size: 12px;
		color: var(--text-hint);
	}
	.name,
	.facing {
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}
	.name {
		flex-shrink: 0;
		max-width: 60%;
		font-weight: 600;
		color: var(--text-secondary);
	}
	.alerte {
		color: var(--orange);
	}
	.bien {
		color: var(--green);
	}

	/* Une case par poste qui a parlé : deux messages ne se cachent jamais l'un l'autre. */
	.inbox {
		/* Posé trop petit, le widget perd ses boutons, jamais le message reçu. */
		flex: 1 0 44px;
		display: flex;
		gap: 6px;
	}
	.tile {
		container-type: size;
		flex: 1;
		min-width: 0;
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		gap: 2px;
		overflow: hidden;
		padding: 0 8px;
		border: 2px solid var(--hue);
		border-radius: 6px;
	}
	.empty {
		border: 1px solid var(--border-subtle);
		background: none;
		font-size: 14px;
		color: var(--text-hint);
	}
	.empty.alerte {
		font-size: 20px;
		font-weight: 600;
		color: var(--orange);
	}
	.neuf {
		background: var(--hue);
		color: #000;
	}
	.neuf .word {
		animation: arrive 0.4s;
	}
	@keyframes arrive {
		0%,
		50% {
			opacity: 0;
		}
	}
	.ancien {
		border-style: dashed;
	}
	.tile.vu {
		border: 1px solid var(--border-subtle);
		background: none;
		cursor: default;
	}
	.ancien .word,
	.vu .word {
		color: var(--hue);
	}
	.word {
		font-size: clamp(18px, min(14cqw, 48cqh), 60px);
		font-weight: 700;
		line-height: 1.05;
		white-space: nowrap;
	}
	.from {
		display: flex;
		flex-wrap: wrap;
		max-width: 100%;
		justify-content: center;
		column-gap: 12px;
		font-size: clamp(12px, 15cqh, 18px);
		line-height: 1.2;
	}
	/* La place manque : le nom se coupe, jamais l'âge. */
	.who {
		display: flex;
		max-width: 100%;
		white-space: pre;
	}
	.de {
		min-width: 0;
		overflow: hidden;
		text-overflow: ellipsis;
	}
	.vu .from {
		font-weight: 400;
		color: var(--text-secondary);
	}

	/* Peu de hauteur : le mot à gauche, le reste à droite. */
	@container messages (max-height: 180px) {
		.head,
		.inbox {
			margin-bottom: -2px;
		}
		.inbox {
			flex-basis: 40px;
		}
		.tile {
			flex-direction: row;
			justify-content: space-between;
			gap: 10px;
		}
		.empty {
			justify-content: center;
		}
		.word {
			font-size: clamp(16px, min(9cqw, 72cqh), 34px);
		}
		.from {
			flex-direction: column;
			align-items: flex-end;
			font-size: 12px;
			white-space: nowrap;
		}
	}
	/* Deux postes ont parlé, et la place manque : l'âge reste, la consigne part. */
	@container messages (max-height: 180px) and (max-width: 480px) {
		.tile:not(:only-child) {
			flex-direction: column;
			justify-content: center;
			gap: 0;
		}
		.tile:not(:only-child) .hint {
			display: none;
		}
	}

	.mine {
		flex-shrink: 0;
		height: 28px;
		display: flex;
		align-items: center;
		gap: 10px;
		font-size: 14px;
		white-space: nowrap;
	}
	.outcome {
		overflow: hidden;
		text-overflow: ellipsis;
		font-size: 16px;
		font-weight: 600;
	}
	/* Deux écrans par poste, trois postes : ce sont les noms qu'il faut pouvoir lire. */
	.age {
		flex-shrink: 1000;
		overflow: hidden;
		text-overflow: ellipsis;
		color: var(--text-secondary);
	}
	.failed {
		overflow: hidden;
		text-overflow: ellipsis;
		font-weight: 600;
		color: var(--red);
	}
	.withdraw {
		flex-shrink: 0;
		height: 100%;
		margin-left: auto;
		padding: 0 12px;
		font-size: 13px;
	}

	.buttons {
		flex-shrink: 0;
		height: clamp(40px, 28cqh, 80px);
		display: grid;
		grid-template-columns: repeat(4, 1fr);
		gap: 6px;
	}
	.buttons button {
		overflow: hidden;
		padding: 2px 4px;
		border-color: var(--hue);
		font-size: clamp(12px, 4.2cqw, 20px);
		line-height: 1.1;
	}
	.buttons .on {
		background: var(--hue);
		color: #000;
	}
	/* Étroit : quatre mots ne tiennent plus sur une ligne. */
	@container messages (max-width: 260px) {
		.buttons {
			height: clamp(64px, 40cqh, 120px);
			grid-template-columns: repeat(2, 1fr);
		}
		.buttons button {
			font-size: 14px;
		}
	}
	@container messages (max-width: 340px) {
		.age {
			display: none;
		}
	}
</style>
