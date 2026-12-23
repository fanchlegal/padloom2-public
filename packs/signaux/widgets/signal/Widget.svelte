<script lang="ts">
	import type { WidgetProps } from '$lib/widgets/contract';
	import { follow, newId, type Link } from '../../ui/link';
	import { ago, summary, WORDS, type BoothState, type Signal } from '../../ui/signal';

	// Prévenir un poste des coulisses. Un bouton ne s'allume que quand le serveur a pris le signal, et la
	// ligne du haut dit ce qu'en fait le téléphone : rien n'est supposé.
	let { widget, interactive = false }: WidgetProps = $props();

	const CONFIRM_MS = 2000;

	const name = $derived(String(widget.style.label ?? '').trim());
	const viewId = $derived(widget.view_id);

	let live = $state.raw<BoothState | null>(null);
	let lost = $state(false);
	/** L'envoi que le serveur n'a pas encore confirmé, puis celui qui n'est pas parti. */
	let pending = $state.raw<{ geste: string; label: string } | null>(null);
	let failed = $state('');
	let timer: ReturnType<typeof setTimeout> | undefined;
	let link: Link | undefined;

	const line = $derived(summary(live, lost));
	const signal = $derived(live && !lost ? live.signal : 'repos');

	function settle(label = '') {
		clearTimeout(timer);
		pending = null;
		failed = label;
	}

	$effect(() => {
		if (!interactive || !name) return;
		link = follow<BoothState>(
			`/ws/signaux/regie?vue=${viewId}&poste=${encodeURIComponent(name)}`,
			(next) => {
				live = next;
				lost = false;
				if (pending && next.geste === pending.geste) settle();
			},
			() => {
				lost = true;
				if (pending) settle(pending.label);
			}
		);
		return () => {
			link?.stop();
			link = undefined;
			live = null;
			lost = false;
			settle();
		};
	});

	function send(next: Signal['signal'], label: string) {
		if (!link || !live || lost) return;
		settle();
		const geste = newId();
		pending = { geste, label };
		timer = setTimeout(() => settle(label), CONFIRM_MS);
		link.send({ signal: next, geste, t: link.now() });
	}
</script>

<div class="signal">
	<div class="head">
		<span class="name">{name || 'Signal'}</span>
		{#if live && !lost && live.telephones > 0}
			<span class="phones">
				{live.telephones} téléphone{live.telephones > 1 ? 's' : ''}
			</span>
		{/if}
	</div>
	<div class="line {line.tone}" role="status">
		{#if !name}
			Donne un nom à ce poste
		{:else if !interactive}
			<!-- Dans l'éditeur, rien n'est relié. -->
			Au repos
		{:else}
			{line.text}
		{/if}
	</div>
	{#if failed && !lost}
		<div class="failed" role="alert">« {failed} » n’est pas parti</div>
	{:else if signal !== 'repos'}
		<div class="age">{WORDS[signal]}, il y a {ago(live!.depuis)}</div>
	{/if}
	<div class="buttons">
		<button
			type="button"
			class="prepare"
			class:on={signal === 'prepare'}
			aria-pressed={signal === 'prepare'}
			disabled={!interactive || !live || lost}
			onclick={() => send('prepare', WORDS.prepare)}>{WORDS.prepare}</button
		>
		<button
			type="button"
			class="top"
			class:on={signal === 'top'}
			aria-pressed={signal === 'top'}
			disabled={!interactive || !live || lost}
			onclick={() => send('top', WORDS.top)}>{WORDS.top}</button
		>
		<button
			type="button"
			disabled={!interactive || signal === 'repos'}
			onclick={() => send('repos', 'Annuler')}>Annuler</button
		>
	</div>
</div>

<style>
	.signal {
		container-type: size;
		width: 100%;
		height: 100%;
		display: flex;
		flex-direction: column;
		gap: 4px;
		overflow: hidden;
		padding: 8px 10px;
		border: 1px solid var(--border-subtle);
		border-radius: 8px;
		background: var(--surface-1);
		user-select: none;
		-webkit-user-select: none;
	}
	.head {
		flex-shrink: 0;
		display: flex;
		justify-content: space-between;
		gap: 8px;
		font-size: 12px;
		color: var(--text-hint);
	}
	.name {
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
		font-weight: 600;
		color: var(--text-secondary);
	}
	.phones {
		flex-shrink: 0;
	}
	.line {
		font-size: clamp(14px, 8cqw, 24px);
		font-weight: 600;
		line-height: 1.15;
		color: var(--text-primary);
	}
	.bien {
		color: var(--green);
	}
	.alerte {
		color: var(--orange);
	}
	.age,
	.failed {
		font-size: 12px;
		color: var(--text-secondary);
	}
	.failed {
		color: var(--red);
	}
	.buttons {
		flex: 1;
		min-height: 34px;
		max-height: 72px;
		margin-top: auto;
		display: flex;
		gap: 6px;
	}
	button {
		flex: 1 1 auto;
		min-width: 0;
		overflow: hidden;
		padding: 4px 8px;
		border: 1px solid var(--border-visible);
		border-radius: 6px;
		background: var(--surface-2);
		color: var(--text-primary);
		font-size: clamp(12px, 5.5cqw, 16px);
		font-weight: 600;
		line-height: 1.1;
		touch-action: manipulation;
	}
	button:disabled {
		opacity: 0.5;
		cursor: default;
	}
	.prepare {
		border-color: #d97706;
	}
	.top {
		border-color: #16a34a;
	}
	.prepare.on {
		background: #d97706;
		color: #000;
	}
	.top.on {
		background: #16a34a;
		color: #000;
	}
</style>
