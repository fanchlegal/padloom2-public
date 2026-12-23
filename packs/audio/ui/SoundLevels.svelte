<script lang="ts">
	import { projectStore } from '$lib/project-store.svelte';
	import { audioApi, type SoundLevel, type SoundLevels } from '../api';

	// Le niveau perçu de chaque son du projet, et la correction proposée (DEC-186). Le serveur mesure en
	// arrière-plan : tant qu'il reste des sons à mesurer, on revient voir chaque seconde.
	const AGAIN_MS = 1000;

	let levels = $state<SoundLevels | null>(null);
	let error = $state('');
	let busy = $state(false);
	let last = 0;
	let timer: ReturnType<typeof setTimeout> | undefined;

	const sounds = $derived(levels?.sounds ?? []);
	const pending = $derived(sounds.filter((s) => s.state === 'pending').length);
	const toAccept = $derived(sounds.filter((s) => s.proposal !== 0 && !s.here));
	const corrected = $derived(sounds.filter((s) => s.gain !== null));

	async function show(asked: Promise<SoundLevels>, projectId: number) {
		const mine = ++last;
		clearTimeout(timer);
		try {
			const found = await asked;
			if (mine !== last) return; // projet changé, ou autre demande partie entre-temps
			levels = found;
			error = '';
		} catch (e) {
			if (mine === last) error = (e as Error).message;
		}
		if (mine === last && levels?.sounds.some((s) => s.state === 'pending'))
			timer = setTimeout(() => show(audioApi.getSoundLevels(projectId), projectId), AGAIN_MS);
	}

	$effect(() => {
		const projectId = projectStore.currentProjectId;
		levels = null;
		if (projectId !== null) show(audioApi.getSoundLevels(projectId), projectId);
		return () => {
			last++;
			clearTimeout(timer);
		};
	});

	async function change(ask: (projectId: number) => Promise<SoundLevels>) {
		const projectId = projectStore.currentProjectId;
		if (projectId === null) return;
		busy = true;
		await show(ask(projectId), projectId);
		busy = false;
	}
	const accept = (list: SoundLevel[]) =>
		change((id) =>
			audioApi.acceptSoundLevels(
				id,
				list.map((s) => s.file)
			)
		);
	const remove = (list: SoundLevel[]) =>
		change((id) =>
			audioApi.removeSoundLevels(
				id,
				list.map((s) => s.sound ?? '')
			)
		);

	const number = (n: number) =>
		n
			.toLocaleString('fr-FR', { minimumFractionDigits: 1, maximumFractionDigits: 1 })
			.replace('-', '−');
	const signed = (n: number) => `${n > 0 ? '+' : ''}${number(n)} dB`;

	/** De combien ce son restera sous le niveau commun, faute de marge avant la saturation. */
	const short = (s: SoundLevel) => (levels?.target ?? 0) - (s.lufs ?? 0) - (s.gain ?? s.proposal);

	function verdict(s: SoundLevel): string {
		if (s.state === 'pending') return 'Mesure en cours…';
		if (s.state === 'missing') return 'Fichier introuvable';
		if (s.state === 'unreadable') return 'Fichier illisible';
		if (s.state === 'silent') return 'Silence : rien à mesurer';
		if (s.state === 'unused')
			return `Corrigé : ${signed(s.gain ?? 0)}. Ce son n'est plus utilisé dans ce projet`;
		const left =
			short(s) >= 1 ? `, ${number(short(s))} dB sous le niveau commun faute de marge` : '';
		if (s.gain !== null)
			return `Corrigé : ${signed(s.gain)}${left}${s.here ? '' : ' (accepté dans un autre projet)'}`;
		if (s.proposal !== 0) return `Proposé : ${signed(s.proposal)}${left}`;
		return left
			? `Trop faible de ${number(short(s))} dB, mais le monter le ferait saturer`
			: 'Au bon niveau';
	}
</script>

<section>
	<h2>Niveau des sons</h2>
	<p class="hint">
		Le niveau que l'oreille perçoit, pour chaque son du projet, et la correction qui l'amène au
		niveau commun ({number(levels?.target ?? -18)} LUFS). Rien ne change sans ton accord. Une correction
		compte à partir de la lecture suivante, dans tous les projets qui jouent ce son ; le fichier n'est
		jamais modifié.
	</p>

	{#if error}<p class="error" role="alert">{error}</p>{/if}

	{#if levels && sounds.length === 0}
		<p class="hint">Aucun bloc de ce projet ne joue de son.</p>
	{:else if levels}
		<div class="all">
			<button
				type="button"
				class="btn btn-primary"
				disabled={busy || toAccept.length === 0}
				onclick={() => accept(toAccept)}>Tout accepter ({toAccept.length})</button
			>
			<button
				type="button"
				class="btn btn-secondary"
				disabled={busy || corrected.length === 0}
				onclick={() => remove(corrected)}>Tout retirer ({corrected.length})</button
			>
			<span class="hint" role="status">
				{pending ? `Encore ${pending} ${pending > 1 ? 'sons' : 'son'} à mesurer` : ''}
			</span>
		</div>
		<ul>
			{#each sounds as s (s.state + s.file + s.sound)}
				<li>
					<div class="what">
						<span class="file">{s.file}</span>
						<span class="verdict" class:bad={s.state === 'missing' || s.state === 'unreadable'}>
							{verdict(s)}
						</span>
					</div>
					<span class="lufs">{s.lufs === null ? '' : `${number(s.lufs)} LUFS`}</span>
					<div class="actions">
						{#if s.proposal !== 0 && !s.here}
							<button
								type="button"
								class="btn btn-secondary"
								disabled={busy}
								aria-label={`Accepter la correction de ${s.file}`}
								onclick={() => accept([s])}
								>{s.gain === null ? 'Accepter' : 'Garder ici aussi'}</button
							>
						{/if}
						{#if s.gain !== null}
							<button
								type="button"
								class="btn btn-secondary"
								disabled={busy}
								aria-label={`Retirer la correction de ${s.file}`}
								onclick={() => remove([s])}>Retirer</button
							>
						{/if}
					</div>
				</li>
			{/each}
		</ul>
	{/if}
</section>

<style>
	section {
		margin-top: 32px;
	}
	h2 {
		font-size: 14px;
		margin: 0 0 4px;
	}
	.hint {
		font-size: 12px;
		color: var(--text-hint);
		margin: 0 0 8px;
		line-height: 1.5;
	}
	.error {
		color: var(--red);
		font-size: 13px;
	}
	.all {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 8px;
		margin: 12px 0;
	}
	.all .hint {
		margin: 0;
	}
	ul {
		list-style: none;
		margin: 0;
		padding: 0;
	}
	li {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 6px 12px;
		min-height: 48px;
		padding: 6px 0;
		border-top: 1px solid var(--border-subtle);
		font-size: 13px;
	}
	.what {
		flex: 1 1 240px;
		min-width: 0;
		display: flex;
		flex-direction: column;
		gap: 2px;
	}
	.file {
		overflow-wrap: anywhere;
	}
	.verdict {
		font-size: 12px;
		color: var(--text-secondary);
	}
	.verdict.bad {
		color: var(--red);
	}
	.lufs {
		font-variant-numeric: tabular-nums;
		color: var(--text-secondary);
		white-space: nowrap;
	}
	.actions {
		display: flex;
		gap: 6px;
	}
</style>
