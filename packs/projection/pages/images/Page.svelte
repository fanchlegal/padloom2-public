<script lang="ts">
	import type { PageProps } from '$lib/pages/registry';
	import { invalidateEntities } from '$lib/entities.svelte';
	import { projectionApi, type FileUsage, type ProjectionFile } from '../../api';
	import Status from '../../ui/Status.svelte';

	let {}: PageProps = $props();

	// Déclarer → Projection : les images et les vidéos que les blocs peuvent choisir, l'état de l'écran
	// du public et la porte vers lui. La bibliothèque est commune à tous les projets, comme les sons.

	let images = $state<ProjectionFile[] | null>(null);
	let videos = $state<ProjectionFile[] | null>(null);
	let errors = $state<string[]>([]);
	let busy = $state('');
	let dragging = $state(false);
	let fileInput: HTMLInputElement;

	async function refresh() {
		try {
			[images, videos] = await Promise.all([
				projectionApi.listImages(),
				projectionApi.listVideos()
			]);
			invalidateEntities('files'); // les menus des blocs
		} catch (e) {
			errors = [...errors, (e as Error).message];
		}
	}
	refresh();

	async function uploadImage(file: File) {
		// Le serveur reconnaît une image à ses premiers octets ; un fichier abîmé plus loin ne se
		// voit qu'en l'ouvrant, et mieux vaut l'apprendre ici que devant le public.
		const bitmap = await createImageBitmap(file).catch(() => null);
		if (!bitmap) throw new Error('image illisible (formats lus : JPEG, PNG, WebP, GIF)');
		bitmap.close();
		await projectionApi.uploadImage(file);
	}

	/** Ce navigateur sait-il montrer cette vidéo ? */
	async function readable(file: File): Promise<boolean> {
		const video = document.createElement('video');
		const source = URL.createObjectURL(file);
		const answer = await new Promise<boolean>((done) => {
			// Sans image (son seul, ou codec inconnu), la largeur est nulle.
			video.onloadeddata = () => done(video.videoWidth > 0);
			video.onerror = () => done(false);
			setTimeout(() => done(false), 10_000);
			video.muted = true;
			video.preload = 'auto';
			video.src = source;
		});
		video.removeAttribute('src');
		video.load();
		URL.revokeObjectURL(source);
		return answer;
	}

	async function uploadVideo(file: File) {
		// L'écran est peut-être un autre navigateur, qui saurait la lire : on prévient sans interdire.
		if (
			!(await readable(file)) &&
			!confirm(
				`Ce navigateur ne sait pas lire « ${file.name} ». L’écran ne le saura sans doute pas non plus : ` +
					'mieux vaut refaire la vidéo en MP4 (H.264). L’importer quand même ?'
			)
		)
			return;
		await projectionApi.uploadVideo(file, (share) => {
			busy = `Import… ${Math.floor(share * 100)} %`;
		});
	}

	async function upload(files: File[]) {
		if (busy || files.length === 0) return;
		errors = [];
		for (const file of files) {
			busy = 'Import…';
			try {
				await (file.type.startsWith('video/') ? uploadVideo(file) : uploadImage(file));
			} catch (e) {
				errors = [...errors, `${file.name} : ${(e as Error).message}`];
			}
		}
		busy = '';
		await refresh();
	}

	const SHOWN = 8;
	const lines = (places: string[]) =>
		places
			.slice(0, SHOWN)
			.map((p) => `• ${p}`)
			.concat(places.length > SHOWN ? [`… et ${places.length - SHOWN} autres endroits`] : [])
			.join('\n');

	function warning({ blocks, places, scripts }: FileUsage) {
		const shown = blocks
			? `\n\n${blocks > 1 ? `${blocks} blocs le projettent et ne feront` : '1 bloc le projette et ne fera'} plus rien :\n${lines(places)}`
			: '';
		const named = scripts.length ? `\n\nUn script écrit son nom :\n${lines(scripts)}` : '';
		return shown + named || '\n\nAucun bloc ne le projette.';
	}

	async function remove(file: ProjectionFile, from: (name: string) => Promise<void>) {
		errors = [];
		try {
			const usage = await projectionApi.usage(file.name);
			if (!confirm(`Supprimer « ${file.name} » ?${warning(usage)}`)) return;
			await from(file.name);
		} catch (e) {
			errors = [(e as Error).message];
		}
		await refresh();
	}

	const weight = (bytes: number) =>
		bytes < 1e6
			? `${Math.max(1, Math.round(bytes / 1e3))} ko`
			: `${(bytes / 1e6).toLocaleString('fr-FR', { maximumFractionDigits: 1 })} Mo`;
</script>

{#snippet foot(file: ProjectionFile, from: (name: string) => Promise<void>)}
	<span class="name" title={file.name}>{file.name}</span>
	<div class="foot">
		<span>{weight(file.size)}</span>
		<button type="button" class="btn btn-danger" onclick={() => remove(file, from)}
			>Supprimer</button
		>
	</div>
{/snippet}

<div
	class="page"
	class:dragging
	role="region"
	aria-label="Images et vidéos de projection"
	ondragover={(e) => {
		e.preventDefault();
		dragging = true;
	}}
	ondragleave={() => (dragging = false)}
	ondrop={(e) => {
		e.preventDefault();
		dragging = false;
		upload([...(e.dataTransfer?.files ?? [])]);
	}}
>
	<div class="page-header">
		<div>
			<div class="eyebrow">Déclarer</div>
			<h1>Projection</h1>
		</div>
		<div class="header-actions">
			<a class="btn btn-secondary" href="/p/projection/ecran" target="_blank">Ouvrir l’écran ↗</a>
			<button
				type="button"
				class="btn btn-primary"
				disabled={!!busy}
				onclick={() => fileInput.click()}>{busy || '+ Importer images ou vidéos'}</button
			>
			<input
				bind:this={fileInput}
				type="file"
				accept="image/jpeg,image/png,image/webp,image/gif,video/*"
				multiple
				hidden
				onchange={(e) => {
					upload([...(e.currentTarget.files ?? [])]);
					e.currentTarget.value = '';
				}}
			/>
		</div>
	</div>

	<p class="hint">
		L’écran est la page à mettre en plein écran sur le vidéoprojecteur (double-clic ou touche F).
		Elle reste noire jusqu’à ce qu’un pad y projette une image, une vidéo ou la caméra. Image de
		travers, caméra à préparer : dans l’écran, garde la touche C appuyée deux secondes.
	</p>
	<div class="now"><Status /></div>

	{#each errors as error, i (i)}<p class="error" role="alert">{error}</p>{/each}

	{#if images?.length}
		<h2>Images</h2>
		<ul class="files">
			{#each images as image (image.id)}
				<li>
					<img src={image.url} alt="" loading="lazy" />
					{@render foot(image, projectionApi.deleteImage)}
				</li>
			{/each}
		</ul>
	{/if}
	{#if videos?.length}
		<h2>Vidéos</h2>
		<ul class="files">
			{#each videos as video (video.id)}
				<li>
					<!-- Muette au départ : la régie est souvent branchée sur la sono. -->
					<video src={video.url} preload="metadata" controls muted></video>
					{@render foot(video, projectionApi.deleteVideo)}
				</li>
			{/each}
		</ul>
	{/if}
	{#if images?.length === 0 && videos?.length === 0}
		<p class="hint">Aucune image ni vidéo. Importe-les, ou glisse-les sur cette page.</p>
	{/if}
</div>

<style>
	.page {
		flex: 1;
		padding: 24px;
		outline: 2px dashed transparent;
		outline-offset: -8px;
	}
	.page.dragging {
		outline-color: var(--accent);
	}
	.header-actions {
		display: flex;
		gap: 8px;
	}
	.hint {
		font-size: 13px;
		color: var(--text-hint);
	}
	.error {
		font-size: 13px;
		color: var(--red);
	}
	.now {
		max-width: 480px;
		margin: 12px 0;
		padding: 8px 10px;
		border: 1px solid var(--border-subtle);
		border-radius: 8px;
	}
	h2 {
		margin: 20px 0 8px;
		font-size: 14px;
	}
	.files {
		list-style: none;
		margin: 0;
		padding: 0;
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
		gap: 12px;
	}
	.files li {
		display: flex;
		flex-direction: column;
		gap: 6px;
		padding: 8px;
		border: 1px solid var(--border-subtle);
		border-radius: 8px;
		background: var(--surface-1);
	}
	.files img,
	.files video {
		width: 100%;
		aspect-ratio: 16 / 9;
		object-fit: contain;
		background: #000;
		border-radius: 4px;
	}
	.name {
		font-size: 13px;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}
	.foot {
		display: flex;
		align-items: center;
		justify-content: space-between;
		font-size: 11px;
		color: var(--text-hint);
	}
</style>
