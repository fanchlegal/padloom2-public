<script lang="ts">
	import { follow, newId, type Link } from './link';
	import { Arrivals, wordOf } from './messages';
	import { Finger, front, type PhoneView } from './phone';
	import Problem from './Problem.svelte';
	import { ago, WORDS } from './signal';

	// Le poste choisi, en plein écran : son signal, sinon le message d'un autre poste, sinon du noir. Un seul
	// des deux à la fois, et le bouton « Problème » toujours en bas.
	let { project, name }: { project: string; name: string } = $props();

	let live = $state.raw<PhoneView | null>(null);
	let lost = $state(false);
	/** Le dernier signal auquel on a dit « Prêt », et les messages touchés que le serveur n'a pas confirmés. */
	let answered = $state('');
	let touched = $state.raw<string[]>([]);
	let late = $state(false);
	let link = $state.raw<Link>();
	let gone = false;
	const finger = new Finger();
	const arrivals = new Arrivals();

	const shown = $derived(front(live, lost));
	const now = $derived(shown.phase);
	const message = $derived(shown.message);
	const calm = $derived(now !== 'prepare' && now !== 'top' && !message);
	/** Touché, et pas encore confirmé par le serveur. L'écran le montre tout de suite : on n'appuie pas deux fois. */
	const sending = $derived(
		message
			? touched.includes(message.geste)
			: now === 'prepare' && !live!.pret && answered === live!.geste
	);
	const seen = $derived(calm && live ? live.autres.filter((m) => m.vu) : []);

	$effect(() => finger.show(shown.target, Date.now()));

	/** Le même après un rechargement : la régie ne voit pas un second téléphone, et « Prêt » reste dit. */
	function phoneId(): string {
		try {
			const id = sessionStorage.getItem('signaux:telephone') ?? newId();
			sessionStorage.setItem('signaux:telephone', id);
			return id;
		} catch {
			return newId();
		}
	}

	const report = () =>
		link?.send({
			visible: !document.hidden,
			geste: live?.geste ?? '',
			pret: answered,
			// Un message caché par un signal n'est pas affiché, et la régie doit le savoir.
			affiche: message ? [message.geste] : [],
			vu: touched,
			t: link.now()
		});

	function take(next: PhoneView) {
		// Page cachée : on ne garde rien, pour qu'elle ne se rallume pas sur un vieux signal.
		if (!document.hidden) {
			live = next;
			lost = false;
			touched = touched.filter((geste) => next.autres.some((m) => m.geste === geste && !m.vu));
			// Seulement celui qu'on voit : un message découvert après un signal a déjà son âge.
			arrivals.note(message ? [message] : [], Date.now());
			late = !!message && arrivals.look(message) === 'ancien';
		}
		report();
	}

	function lose() {
		lost = true;
		// Un doigt d'avant la coupure ne répondra pas plus tard, quand plus personne n'y pense : ce que le
		// serveur n'a pas reçu revient à l'écran, à toucher de nouveau.
		touched = [];
		answered = '';
		arrivals.note([], Date.now());
	}

	$effect(() => {
		link = follow<PhoneView>(
			`/ws/signaux/telephone?projet=${encodeURIComponent(project)}&poste=${encodeURIComponent(name)}&tel=${phoneId()}`,
			take,
			lose
		);
		stayAwake();
		return () => {
			gone = true;
			link?.stop();
			lock?.release();
		};
	});

	function answer(target: string) {
		if (!target) return;
		if (message) touched = [...new Set([...touched, message.geste])];
		else answered = live!.geste;
		report();
	}

	// ----- Garder l'écran allumé

	let lock: WakeLockSentinel | undefined;
	let mayDim = $state(false);

	/** Refusé hors HTTPS ou localhost, et parfois par l'économie d'énergie : la page le dit. */
	async function stayAwake() {
		if (document.hidden || (lock && !lock.released)) return;
		try {
			const got = await navigator.wakeLock.request('screen');
			lock = got;
			mayDim = false;
			got.onrelease = () => {
				if (!gone && !document.hidden) mayDim = true;
			};
			if (gone) got.release();
		} catch {
			mayDim = true;
		}
	}

	function visibility() {
		if (document.hidden) lose();
		else stayAwake();
		report();
	}
</script>

<svelte:document onvisibilitychange={visibility} />

<main class="screen signaux">
	<div
		class="stage {message ? `message ${message.message}` : now}"
		class:late={message && late}
		class:sending
	>
		<!-- Un seul bouton, tout l'écran : dans le noir, on ne vise pas. -->
		<button
			type="button"
			class="touch"
			onpointerdown={() => answer(finger.down(Date.now()))}
			onclick={() => {
				stayAwake();
				answer(finger.click(Date.now()));
			}}
			oncontextmenu={(e) => e.preventDefault()}
		>
			{#key message?.geste ?? live?.geste}
				<span class="content" role="status">
					{#if now === 'prepare'}
						<span class="word">{WORDS.prepare}</span>
						<span class="line">
							{live?.pret
								? '✓ Prêt : la régie le voit'
								: sending
									? 'Prêt : envoi…'
									: 'Touche l’écran pour répondre Prêt'}
						</span>
					{:else if now === 'top'}
						<span class="word top-word">{WORDS.top}</span>
					{:else if now === 'perdu'}
						<span class="line bad">{live || lost ? 'Liaison perdue' : 'Connexion…'}</span>
						{#if live || lost}
							<span class="small">Rien ne peut arriver ni partir. Reconnexion en cours.</span>
						{/if}
					{:else if now === 'absent'}
						<span class="line bad">Le poste « {name} » n’existe plus</span>
						<span class="small">La régie l’a renommé ou effacé.</span>
					{:else if message}
						<span class="line">{message.de}</span>
						<span class="word">{wordOf(message.message)}</span>
					{:else}
						<span class="line dim">En attente</span>
					{/if}
				</span>
			{/key}
			<!-- Hors de l'annonce vocale : ce texte change à chaque seconde. -->
			{#if message}
				<span class="small">il y a {ago(message.depuis)}</span>
				<span class="line">
					{sending ? 'Vu : envoi…' : 'Touche l’écran : vu'}
				</span>
			{:else if now === 'passe'}
				<span class="small">Dernier top il y a {ago(live!.depuis)}</span>
			{:else if now === 'prepare' && live!.depuis >= 5}
				<span class="small">depuis {ago(live!.depuis)}</span>
			{/if}
			{#if shown.waiting && now !== 'top'}
				<span class="small">
					{shown.waiting}
					{message ? 'autre ' : ''}message{shown.waiting > 1 ? 's' : ''} ensuite
				</span>
			{/if}
			{#each seen as m (m.geste)}
				<span class="small">✓ {m.de} : {wordOf(m.message)}, il y a {ago(m.depuis)}</span>
			{/each}
		</button>
		<div class="post">
			<span>{name}</span>
			{#if calm}
				<a href="/p/signaux">Changer de poste</a>
			{/if}
		</div>
		{#if mayDim && calm}
			<p class="dimming">
				Cette page ne peut pas garder l’écran allumé : coupe la mise en veille dans les réglages du
				téléphone.
			</p>
		{/if}
	</div>
	{#if link && now !== 'absent'}
		<Problem {live} {lost} {link} />
	{/if}
</main>

<style>
	.screen {
		position: fixed;
		inset: 0;
		z-index: 1000;
		display: flex;
		flex-direction: column;
		background: #000;
		color: #8a8a8a;
		user-select: none;
		-webkit-user-select: none;
	}
	.stage {
		position: relative;
		flex: 1;
		min-height: 0;
		display: flex;
		flex-direction: column;
	}
	/* Teintes moyennes et mot noir : visible de loin, sans blanc qui éblouit. */
	.prepare {
		background: #d97706;
		color: #000;
	}
	.top {
		background: #16a34a;
		color: #000;
	}
	/* L'orange et le vert sont aux signaux : « Attends » et « Prêt » n'ont pas ici leur couleur de la régie,
	   qui de loin se lirait « Prépare-toi » et « Top ». */
	.message {
		--hue: #0ea5e9;
		background: var(--hue);
		color: #000;
	}
	.message.probleme {
		--hue: #ef4444;
	}
	/* Pas un nouveau message : le mot reste, l'écran n'est plus rempli. */
	.message.late {
		background: #000;
		color: var(--hue);
		outline: 4px dashed var(--hue);
		outline-offset: -8px;
	}
	/* L'appui est pris : tout l'écran s'assombrit, sans attendre la régie. */
	.sending {
		filter: brightness(0.6);
	}
	.touch {
		flex: 1;
		min-height: 0;
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		gap: 2vmin;
		padding: 40px 16px 12px;
		border: 0;
		background: none;
		color: inherit;
		cursor: default;
		touch-action: manipulation;
		-webkit-touch-callout: none;
		-webkit-tap-highlight-color: transparent;
	}
	.touch:focus-visible {
		outline: 2px solid currentColor;
		outline-offset: -8px;
	}
	/* Le mot change sous un doigt posé : c'est le bouton qui est touché, pas lui. */
	.touch > * {
		pointer-events: none;
	}
	.content {
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 2vmin;
		text-align: center;
	}
	/* Deux fois le même signal à la suite : le mot s'efface un instant, sinon rien ne bougerait. */
	.prepare .content,
	.top .content,
	.message .content {
		animation: arrive 0.2s;
	}
	@keyframes arrive {
		0%,
		50% {
			opacity: 0;
		}
	}
	.word {
		font-size: min(16vw, 38vh);
		font-weight: 700;
		line-height: 1;
		white-space: nowrap;
	}
	.message .word {
		font-size: min(15vw, 24vh);
	}
	.top-word {
		font-size: min(42vw, 55vh);
	}
	.line {
		font-size: clamp(20px, 6vmin, 40px);
		font-weight: 600;
		line-height: 1.25;
		overflow-wrap: anywhere;
	}
	.dim {
		font-weight: 400;
	}
	.small {
		font-size: clamp(16px, 4.5vmin, 26px);
		line-height: 1.35;
		overflow-wrap: anywhere;
	}
	.bad {
		color: #f2837a;
	}
	/* Posé sur la zone à toucher, sans rien lui prendre. */
	.post {
		position: absolute;
		inset: 0 0 auto;
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 16px;
		height: 44px;
		margin-top: env(safe-area-inset-top);
		padding: 0 max(16px, env(safe-area-inset-right)) 0 max(16px, env(safe-area-inset-left));
		font-size: 16px;
		pointer-events: none;
	}
	.post span {
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}
	.post a {
		flex-shrink: 0;
		padding: 12px 0;
		font-size: 14px;
		color: #8a8a8a;
		pointer-events: auto;
	}
	.dimming {
		margin: 0;
		padding: 0 16px 12px;
		font-size: 14px;
		line-height: 1.35;
	}
</style>
