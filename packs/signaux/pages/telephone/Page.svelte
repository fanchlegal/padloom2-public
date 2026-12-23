<script lang="ts">
	import { MediaQuery } from 'svelte/reactivity';
	import { page } from '$app/state';
	import type { PageProps } from '$lib/pages/registry';
	import { signalsApi, type Post } from '../../api';
	import Codes from '../../ui/Codes.svelte';
	import Phone from '../../ui/Phone.svelte';

	let {}: PageProps = $props();

	// Pour un téléphone, en coulisses, dans le noir : par-dessus le menu de l'application, jamais de
	// blanc. Le poste choisi est dans l'adresse : recharger la page, ou l'enregistrer, le garde.
	const project = $derived(page.url.searchParams.get('projet'));
	const name = $derived(page.url.searchParams.get('poste'));
	const chosen = $derived(!!project && !!name);

	// ----- Choisir son poste

	/** Un ordinateur, ou une tablette : de quoi montrer les QR codes à un téléphone. */
	const large = new MediaQuery(
		'(hover: hover) and (pointer: fine), (min-width: 700px) and (min-height: 500px)'
	);

	let posts = $state<Post[] | null>(null);
	let failed = $state('');
	const severalProjects = $derived(new Set(posts?.map((p) => p.projet_id)).size > 1);

	function listPosts() {
		failed = '';
		signalsApi
			.listPosts()
			.then((found) => (posts = found))
			.catch((e) => (failed = (e as Error).message));
	}
	$effect(() => {
		if (!chosen) listPosts();
	});

	const address = (p: Post) => `?projet=${p.projet_id}&poste=${encodeURIComponent(p.nom)}`;
</script>

{#if !chosen && large.current}
	<Codes {posts} {failed} {address} refresh={listPosts} />
{:else if !chosen}
	<main class="screen signaux choose">
		<h1>Quel est ton poste ?</h1>
		{#if failed}
			<p class="bad" role="alert">{failed}</p>
			<button type="button" class="choice" onclick={listPosts}>Réessayer</button>
		{:else if posts?.length === 0}
			<p>Aucun poste. En régie, pose un widget « Signal » dans une vue et donne-lui un nom.</p>
			<button type="button" class="choice" onclick={listPosts}>Actualiser</button>
		{:else if posts}
			{#each posts as p (`${p.projet_id}/${p.nom}`)}
				<a class="choice" href={address(p)}>
					{p.nom}
					{#if severalProjects}<small>{p.projet}</small>{/if}
				</a>
			{/each}
		{/if}
		<a class="quiet" href="/">Retour à padloom2</a>
	</main>
{:else}
	{#key page.url.search}
		<Phone project={project!} name={name!} />
	{/key}
{/if}

<style>
	/* Tout ce qui entoure la page est retiré tant qu'elle est là : le menu de l'application est plus large
	   qu'un téléphone, et élargirait l'écran avec lui, le mot du signal dépassant à droite. */
	:global(:has(main.signaux) > :not(main.signaux, :has(main.signaux))) {
		display: none !important;
	}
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

	.choose {
		gap: 12px;
		overflow: auto;
		padding: 24px max(20px, env(safe-area-inset-left)) 32px;
		font-size: 16px;
		line-height: 1.4;
	}
	h1 {
		margin: 0 0 8px;
		font-size: 22px;
		font-weight: 600;
		color: #b0b0b0;
	}
	p {
		margin: 0;
	}
	.choice {
		flex-shrink: 0;
		display: flex;
		flex-direction: column;
		justify-content: center;
		min-height: 64px;
		padding: 10px 20px;
		border: 1px solid #444;
		border-radius: 12px;
		background: #141414;
		color: #c8c8c8;
		font-size: 22px;
		text-align: left;
		text-decoration: none;
		overflow-wrap: anywhere;
	}
	small {
		font-size: 14px;
		color: #8a8a8a;
	}
	.quiet {
		padding: 12px 0;
		font-size: 14px;
		color: #8a8a8a;
	}
	.bad {
		color: #f2837a;
	}
</style>
