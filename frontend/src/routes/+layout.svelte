<script lang="ts">
	import '$lib/theme.css';
	import favicon from '$lib/assets/favicon.svg';
	import { page } from '$app/state';
	import { projectStore } from '$lib/project-store.svelte';
	import { api } from '$lib/api';
	import type { EntityKind } from '$lib/types';
	import { navPages } from '$lib/pages/registry';
	import { packVisibility } from '$lib/pack-visibility.svelte';

	let { children } = $props();

	// Les types d'entités éditables viennent du backend, et chacun déclare sa page (R3) : la
	// navigation ne connaît donc ni « Fixtures » ni « Scenes ». Un pack qui ajoute un type
	// d'objet apparaît ici sans qu'on touche à ce fichier.
	//
	// Le filtrage par pack masqué est fait dans un `$derived`, PAS dans le `.then()` du
	// chargement : décocher un pack doit retirer ses entrées tout de suite. Un filtre posé dans
	// la promesse s'évalue une fois et ne réagit plus (constaté à l'essai).
	let entityKinds = $state<EntityKind[]>([]);

	$effect(() => {
		api
			.listEntityKinds()
			.then((kinds) => (entityKinds = kinds))
			.catch(() => (entityKinds = []));
	});

	const entityLinks = $derived<Link[]>(
		entityKinds
			.filter((k) => k.editable && k.page && packVisibility.shows(k.pack))
			.map((k) => link(k.page as string, k.label))
	);

	// Le Player (mode spectacle plein écran) ne doit jamais porter la nav globale
	// — cf. .dev/DECISIONS.md, c'est l'écran que voit le public/l'opérateur en direct.
	const isPlayer = $derived(page.url.pathname.startsWith('/player/'));

	projectStore.load();

	// Les packs masqués suivent le projet actif : changer de projet change ce que montrent les
	// menus et les palettes, sans rechargement de page.
	$effect(() => {
		packVisibility.load(projectStore.currentProjectId);
	});

	type Link = { href: string; label: string; match: (p: string) => boolean };

	function link(href: string, label: string, match?: (p: string) => boolean): Link {
		return { href, label, match: match ?? ((p) => p.startsWith(href)) };
	}

	// Deux niveaux depuis ERGO-01 : la barre mélangeait onze entrées de trois natures
	// différentes, avec deux « Modèles » qui ne parlaient pas de la même chose (des modèles de
	// vue, et des modèles de projecteur apportés par un pack). Désormais : ce qu'on construit
	// d'un côté, ce qu'on déclare de l'autre, l'outil lui-même à plat.
	const BUILD: Link[] = [
		link('/', 'Vues', (p) => p === '/' || p.startsWith('/views/') || p.startsWith('/widgets/')),
		link('/templates', 'Modèles de vue'),
		link('/blocks-library', 'Bibliothèque de blocs'),
		link('/macros', 'Macros')
	];

	const TOOL: Link[] = [link('/projects', 'Projets'), link('/aide', 'Aide')];

	// « Déclarer » : le matériel branché, plus tout ce que les packs apportent (leurs types
	// d'objets, puis leurs pages). Une page de pack qui dit `menu: 'build'` va dans
	// « Construire », après les entrées fixes. Aucun libellé de domaine n'est écrit ici.
	// Les pages d'un pack masqué disparaissent du menu — elles restent atteignables par leur
	// URL, parce que masquer n'est pas éteindre.
	const packLinks = $derived(
		navPages()
			.filter((p) => packVisibility.shows(p.pack))
			.map((p) => ({ ...link(p.href, p.label), menu: p.menu }))
	);
	const declare = $derived<Link[]>([
		link('/devices', 'Périphériques'),
		...entityLinks,
		...packLinks.filter((l) => l.menu === 'declare')
	]);

	const groups = $derived([
		{
			key: 'build',
			label: 'Construire',
			links: [...BUILD, ...packLinks.filter((l) => l.menu === 'build')]
		},
		{ key: 'declare', label: 'Déclarer', links: declare }
	]);

	// Un groupe se marque actif quand une de ses entrées l'est — sinon on ne saurait plus où
	// on se trouve une fois le menu refermé.
	function groupActive(links: Link[], path: string): boolean {
		return links.some((l) => l.match(path));
	}

	// `<details>` natif : pas d'état d'ouverture à tenir à la main. Restent deux comportements
	// que l'élément ne donne pas — refermer au clic ailleurs, et refermer l'autre menu quand on
	// en ouvre un (sinon les deux panneaux se chevauchent).
	let navEl = $state<HTMLElement>();

	function closeMenus(event: MouseEvent) {
		const clicked = event.target instanceof Element ? event.target : null;
		// Un clic sur un lien navigue : on referme tout, y compris son propre menu.
		const keepOpen = clicked?.closest('a') ? null : clicked?.closest('details.menu');
		for (const menu of navEl?.querySelectorAll('details.menu[open]') ?? []) {
			if (menu !== keepOpen) menu.removeAttribute('open');
		}
	}
</script>

<svelte:head>
	<link rel="icon" href={favicon} />
</svelte:head>

<svelte:window onclick={closeMenus} />

{#if isPlayer}
	{@render children()}
{:else}
	<div class="app">
		<nav class="global-nav" bind:this={navEl}>
			<span class="brand">
				<svg class="brand-mark" viewBox="0 0 20 20" fill="none" aria-hidden="true">
					<rect
						x="1"
						y="1"
						width="18"
						height="18"
						rx="5"
						stroke="var(--accent)"
						stroke-width="1.4"
					/>
					<circle cx="6.5" cy="10" r="1.6" fill="var(--accent)" />
					<circle cx="10" cy="6" r="1.6" fill="var(--accent-hover)" />
					<circle cx="13.5" cy="13" r="1.6" fill="var(--blue)" />
				</svg>
				padloom2
			</span>
			{#each groups as group (group.key)}
				{#if group.links.length > 0}
					<details class="menu" class:active={groupActive(group.links, page.url.pathname)}>
						<summary>{group.label}</summary>
						<div class="menu-items">
							{#each group.links as item (item.href)}
								<a href={item.href} class:active={item.match(page.url.pathname)}>{item.label}</a>
							{/each}
						</div>
					</details>
				{/if}
			{/each}
			{#each TOOL as item (item.href)}
				<a href={item.href} class:active={item.match(page.url.pathname)}>{item.label}</a>
			{/each}
			<div class="project-switcher">
				<span class="live-dot"></span>
				<span class="label">Projet</span>
				<select
					value={projectStore.currentProjectId}
					onchange={(e) => projectStore.setCurrent(Number(e.currentTarget.value))}
				>
					{#each projectStore.projects as project (project.id)}
						<option value={project.id}>{project.name}</option>
					{/each}
				</select>
			</div>
		</nav>
		<div class="content">
			{@render children()}
		</div>
	</div>
{/if}

<style>
	.app {
		height: 100vh;
		display: flex;
		flex-direction: column;
	}
	.global-nav {
		flex-shrink: 0;
		height: 52px;
		display: flex;
		align-items: center;
		gap: 4px;
		padding: 0 18px;
		border-bottom: 1px solid var(--border-subtle);
		background: var(--surface-1);
		/* Surtout PAS d'overflow ici : dès qu'un axe n'est plus `visible`, l'autre passe en
		   `auto` (CSS Overflow §3), la barre devient un conteneur de défilement et rogne les
		   menus déroulants — ils s'ouvraient sans rien montrer. Avec quatre entrées elle tient
		   de toute façon, et le Player (le cas du téléphone) n'a pas de barre du tout. */
	}
	.brand {
		display: flex;
		align-items: center;
		gap: 8px;
		font-size: 14px;
		font-weight: 600;
		letter-spacing: -0.01em;
		color: var(--text-primary);
		margin-right: 18px;
	}
	.brand-mark {
		width: 20px;
		height: 20px;
		flex-shrink: 0;
	}
	.global-nav a {
		position: relative;
		padding: 7px 12px;
		border-radius: 7px;
		font-size: 13px;
		font-weight: 500;
		color: var(--text-secondary);
		text-decoration: none;
		transition: color 0.12s ease;
	}
	.global-nav a:hover {
		color: var(--text-primary);
	}
	.global-nav a.active {
		color: var(--text-primary);
	}
	.global-nav a.active::after {
		content: '';
		position: absolute;
		left: 12px;
		right: 12px;
		bottom: -1px;
		height: 2px;
		border-radius: 2px;
		background: var(--accent);
	}
	.menu {
		position: relative;
	}
	.menu summary {
		padding: 7px 12px;
		border-radius: 7px;
		font-size: 13px;
		font-weight: 500;
		color: var(--text-secondary);
		cursor: pointer;
		user-select: none;
		list-style: none;
	}
	.menu summary::-webkit-details-marker {
		display: none;
	}
	.menu summary::after {
		content: '▾';
		font-size: 9px;
		margin-left: 5px;
		opacity: 0.6;
	}
	.menu summary:hover,
	.menu.active summary {
		color: var(--text-primary);
	}
	.menu.active summary {
		position: relative;
	}
	.menu.active summary::before {
		content: '';
		position: absolute;
		left: 12px;
		right: 12px;
		bottom: -16px;
		height: 2px;
		border-radius: 2px;
		background: var(--accent);
	}
	.menu-items {
		position: absolute;
		top: calc(100% + 10px);
		left: 0;
		z-index: 20;
		min-width: 190px;
		display: flex;
		flex-direction: column;
		padding: 5px;
		border-radius: 9px;
		border: 1px solid var(--border-visible);
		background: var(--surface-1);
		box-shadow: 0 10px 28px rgba(0, 0, 0, 0.35);
	}
	.menu-items a {
		white-space: nowrap;
	}
	.menu-items a:hover {
		background: var(--surface-2);
	}
	.menu-items a.active::after {
		display: none;
	}
	.menu-items a.active {
		color: var(--accent);
	}
	.project-switcher {
		margin-left: auto;
		display: flex;
		align-items: center;
		gap: 8px;
		padding: 6px 10px;
		border-radius: 9px;
		background: var(--surface-3);
		border: 1px solid var(--border-visible);
	}
	.live-dot {
		width: 7px;
		height: 7px;
		border-radius: 50%;
		background: var(--green);
		box-shadow: 0 0 0 3px var(--green-soft);
		flex-shrink: 0;
	}
	.project-switcher .label {
		font-size: 11px;
		color: var(--text-hint);
		text-transform: uppercase;
		letter-spacing: 0.06em;
	}
	.project-switcher select {
		background: none;
		border: none;
		outline: none;
		color: var(--text-primary);
		font-size: 13px;
		font-weight: 500;
	}
	.content {
		flex: 1;
		min-height: 0;
		display: flex;
		flex-direction: column;
		overflow: auto;
	}
</style>
