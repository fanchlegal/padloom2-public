<script lang="ts">
	import { request } from '$lib/api';
	import { EMPTY_LIVE, type WidgetProps } from '$lib/widgets/contract';
	import { advance, begin, durationOf, inside, type Hold } from './hold';

	// Un pad qui ne part que si on le garde appuyé : noir, Panic, GO. L'appui se compte ici, dans la page
	// où est le doigt, et rien n'est envoyé avant la fin : un relâchement n'a pas à voyager, il ne peut
	// donc pas se perdre. Au moindre doute, l'appui est abandonné.
	let { widget, interactive = false, live = EMPTY_LIVE, onTrigger }: WidgetProps = $props();

	const ANSWER_MS = 1000;
	const NOTE_MS = 2500;

	const label = $derived(widget.style.label ?? 'Pad');
	const color = $derived(live.color ?? widget.style.color ?? '#b91c1c');
	const duration = $derived(durationOf(widget.style.seconds));
	const seconds = (ms: number, digits = 0) =>
		(ms / 1000).toLocaleString('fr', { minimumFractionDigits: digits, maximumFractionDigits: 1 });

	let hold = $state.raw<Hold | null>(null);
	let sending = $state(false);
	let note = $state('');
	let button: HTMLButtonElement;
	let point: { x: number; y: number } | null = null;
	let frame = 0;
	let attempt = 0;
	let noteTimer: ReturnType<typeof setTimeout> | undefined;

	const part = $derived(sending ? 1 : hold ? Math.min(1, hold.heldMs / duration) : 0);
	const text = $derived(
		!interactive && widget.bindings?.length
			? '⚠ contrôleur : part sans attendre'
			: hold
				? `${seconds(Math.max(0, duration - hold.heldMs), 1)} s`
				: note || `tenir ${seconds(duration)} s`
	);

	function say(message: string) {
		clearTimeout(noteTimer);
		note = message;
		if (message) noteTimer = setTimeout(() => (note = ''), NOTE_MS);
	}

	function press(by: string, at: typeof point) {
		if (!interactive || hold || sending) return;
		say('');
		point = at;
		hold = begin(by, performance.now());
		frame = requestAnimationFrame(tick);
	}

	function cancel(why = 'Annulé') {
		if (!hold) return;
		cancelAnimationFrame(frame);
		hold = null;
		say(why);
	}

	/** Plus personne devant ce pad : même un appui terminé, en attente du serveur, ne part plus. */
	function leave() {
		attempt += 1;
		cancel();
	}

	// À chaque image et non par une minuterie : une page cachée ou figée n'avance plus.
	function tick() {
		if (!hold) return;
		if (point && !inside(button.getBoundingClientRect(), point)) return cancel();
		hold = advance(hold, performance.now());
		if (hold.heldMs < duration) frame = requestAnimationFrame(tick);
		else fire();
	}

	/** Le serveur doit répondre avant qu'on lui envoie l'ordre. Réseau coupé, ou navigateur qui garde la
	 *  requête en file, un ordre parti sans ça arriverait au retour de la liaison, bien trop tard. */
	async function fire() {
		const mine = ++attempt;
		hold = null;
		sending = true;
		try {
			await request('/api/health', {
				cache: 'no-store',
				signal: AbortSignal.timeout(ANSWER_MS)
			});
			if (mine !== attempt) return say('Annulé');
			say('Envoyé');
			onTrigger?.();
		} catch {
			say("Pas de réponse : rien n'est parti");
		} finally {
			sending = false;
		}
	}

	function onPointerDown(e: PointerEvent) {
		if (!interactive || e.button !== 0 || e.ctrlKey) return;
		// Une paume ou une main posée fait plusieurs contacts.
		if (!e.isPrimary) return say('Un seul doigt');
		// Capturé, le doigt sorti du bouton continue de nous dire où il est.
		button.setPointerCapture(e.pointerId);
		press('pointer', { x: e.clientX, y: e.clientY });
	}

	function onPointerMove(e: PointerEvent) {
		if (hold?.by !== 'pointer') return;
		point = { x: e.clientX, y: e.clientY };
		if (e.buttons !== 1 || !inside(button.getBoundingClientRect(), point)) cancel();
	}

	function onKeyDown(e: KeyboardEvent) {
		if (e.key !== ' ' && e.key !== 'Enter') return;
		e.preventDefault();
		if (e.repeat || e.ctrlKey || e.metaKey || e.altKey) return;
		press(e.code, null);
	}

	$effect(() => {
		// Vue relue ou changée, widget remplacé dans sa case, page quittée.
		void widget;
		return leave;
	});
	$effect(() => () => clearTimeout(noteTimer));
</script>

<!-- En capture : avant le bouton, donc jamais pour l'appui qui commence. Un autre doigt ou une autre
     touche, n'importe où dans la page, abandonne l'appui en cours. -->
<svelte:window
	onpointerdowncapture={() => cancel()}
	onkeydowncapture={(e) => !(e.repeat && e.code === hold?.by) && cancel()}
	onblur={leave}
/>
<svelte:document onvisibilitychange={leave} />

<div class="frame" class:held={hold || sending} style:--part={part}>
	<button
		bind:this={button}
		type="button"
		class:inert={!interactive}
		tabindex={interactive ? 0 : -1}
		style:--fond={color}
		aria-label="{label} : garder appuyé {seconds(duration)} secondes"
		onpointerdown={onPointerDown}
		onpointermove={onPointerMove}
		onpointerup={() => cancel('Relâché trop tôt')}
		onpointercancel={() => cancel()}
		onlostpointercapture={() => hold?.by === 'pointer' && cancel()}
		oncontextmenu={(e) => e.preventDefault()}
		onkeydown={onKeyDown}
		onkeyup={(e) => e.code === hold?.by && cancel('Relâché trop tôt')}
		onblur={() => cancel()}
	>
		<span class="label">{label}</span>
		<span class="state">{text}</span>
	</button>
	<span class="spoken" role="status">{note}</span>
</div>

<style>
	/* L'anneau fait le tour du pad, découvert pendant l'appui : il dépasse du doigt, et se lit sans la
	   couleur. Le décompte dit la même chose en chiffres. */
	.frame {
		--tour: var(--part);
		position: relative;
		width: 100%;
		height: 100%;
		border-radius: 8px;
	}
	.held {
		background: conic-gradient(
			var(--text-primary) calc(var(--tour) * 1turn),
			var(--surface-3) calc(var(--tour) * 1turn)
		);
	}
	/* Moins d'animation : l'anneau avance par quarts. */
	@media (prefers-reduced-motion: reduce) {
		.frame {
			--tour: round(down, var(--part), 0.25);
		}
	}
	button {
		position: absolute;
		inset: 0;
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		gap: 2px;
		padding: 4px;
		border: 0;
		border-radius: 8px;
		background: var(--fond);
		/* Texte sombre sur un fond clair, clair sinon : même règle que le Pad. */
		color: var(--text-primary);
		color: lab(from var(--fond) clamp(7, (65 - l) * 1000, 94) 0 0);
		font: inherit;
		font-size: 12px;
		font-weight: 600;
		text-align: center;
		overflow: hidden;
		cursor: pointer;
		/* Au doigt, un appui long ouvrirait le menu du navigateur, sélectionnerait le texte ou défilerait. */
		touch-action: none;
		user-select: none;
		-webkit-user-select: none;
		-webkit-touch-callout: none;
	}
	.held button {
		inset: 7px;
		border-radius: 4px;
	}
	button:focus-visible {
		outline: 2px solid var(--text-primary);
		outline-offset: -4px;
	}
	/* Dans l'éditeur de vue, le clic est pour la sélection. */
	.inert {
		pointer-events: none;
	}
	.label,
	.state {
		max-width: 100%;
		overflow-wrap: anywhere;
	}
	.state {
		font-size: 10px;
		line-height: 1.15;
		font-weight: 500;
		font-variant-numeric: tabular-nums;
	}
	.held .state {
		font-size: 14px;
		font-weight: 700;
	}
	.spoken {
		position: absolute;
		width: 1px;
		height: 1px;
		overflow: hidden;
		clip-path: inset(50%);
	}
</style>
