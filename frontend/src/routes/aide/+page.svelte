<script lang="ts">
	import { Marked } from 'marked';
	import { page } from '$app/state';
	// Les documents sont ceux du dépôt, embarqués à la construction : une seule source, jamais
	// désynchronisée de la version installée.
	import guide from '../../../../docs/user-guide.md?raw';
	import plReference from '../../../../docs/pl.md?raw';

	type Heading = { id: string; text: string; depth: number };

	// Ajouter un document = une ligne ici, rien d'autre.
	const DOCS = [
		{ key: 'guide', label: 'Guide', source: guide },
		{ key: 'pl', label: 'Référence pl', source: plReference }
	];

	// Mêmes ancres que GitHub (`github-slugger`) : minuscules, ponctuation retirée, chaque espace
	// devient un tiret — les accents et les underscores restent. C'est ce qui fait qu'un sommaire
	// écrit à la main dans le markdown (celui de `pl.md`) marche ici comme sur GitHub.
	const slug = (text: string) =>
		text
			.toLowerCase()
			.replace(/[^\p{L}\p{N}_ -]/gu, '')
			.replace(/ /g, '-');

	// Les documents sont écrits par nous (pas de contenu saisi par un utilisateur) : le HTML produit
	// est de confiance.
	function render(markdown: string): { html: string; headings: Heading[] } {
		const found: Heading[] = [];
		const used = new Set<string>();
		const marked = new Marked({
			renderer: {
				heading({ tokens, depth }) {
					const inner = this.parser.parseInline(tokens);
					const text = inner
						.replace(/<[^>]+>/g, '')
						.replace(/&#39;/g, "'")
						.replace(/&quot;/g, '"')
						.replace(/&lt;/g, '<')
						.replace(/&gt;/g, '>')
						.replace(/&amp;/g, '&');
					let id = slug(text) || 'section';
					while (used.has(id)) id += '-bis';
					used.add(id);
					if (depth <= 3) found.push({ id, text, depth });
					return `<h${depth} id="${id}">${inner}</h${depth}>`;
				}
			}
		});
		return { html: marked.parse(markdown) as string, headings: found };
	}

	const current = $derived(DOCS.find((d) => d.key === page.url.searchParams.get('doc')) ?? DOCS[0]);
	const doc = $derived(render(current.source));
</script>

<svelte:head>
	<title>{current.label} — padloom2</title>
</svelte:head>

<div class="help">
	<nav class="toc" aria-label="Sommaire">
		<div class="docs">
			{#each DOCS as d (d.key)}
				<a href="/aide?doc={d.key}" class:current={d.key === current.key}>{d.label}</a>
			{/each}
		</div>
		{#each doc.headings as h (h.id)}
			<a href="#{h.id}" class="depth-{h.depth}">{h.text}</a>
		{/each}
	</nav>
	<article class="doc">
		<!-- eslint-disable-next-line svelte/no-at-html-tags -->
		{@html doc.html}
	</article>
</div>

<style>
	.help {
		display: flex;
		gap: 32px;
		align-items: flex-start;
		max-width: 1200px;
		margin: 0 auto;
		padding: 24px;
		/* `margin: 0 auto` empêche l'étirement dans la colonne parente : sans largeur explicite,
		   un bloc de code large impose la sienne à toute la page dans une fenêtre étroite, au lieu
		   de défiler dans son propre cadre. */
		width: 100%;
	}
	.toc {
		position: sticky;
		top: 16px;
		flex: 0 0 240px;
		max-height: calc(100vh - 32px);
		overflow-y: auto;
		display: flex;
		flex-direction: column;
		gap: 2px;
		font-size: 12px;
	}
	.docs {
		display: flex;
		gap: 4px;
		margin-bottom: 10px;
	}
	.docs a {
		flex: 1;
		text-align: center;
		padding: 5px 6px;
		border: 1px solid var(--border-subtle);
		border-radius: 6px;
		color: var(--text-secondary);
		text-decoration: none;
	}
	.docs a.current {
		background: var(--surface-2);
		color: var(--text-primary);
		font-weight: 600;
	}
	.toc a {
		color: var(--text-secondary);
		text-decoration: none;
		padding: 3px 8px;
		border-radius: 6px;
	}
	.toc a:hover {
		background: var(--surface-2);
		color: var(--text-primary);
	}
	.toc .depth-1 {
		font-weight: 600;
		color: var(--text-primary);
	}
	.toc .depth-3 {
		padding-left: 20px;
		color: var(--text-hint);
	}
	.doc {
		flex: 1;
		min-width: 0;
		font-size: 14px;
		line-height: 1.6;
		color: var(--text-primary);
	}
	.doc :global(h1) {
		font-size: 24px;
		margin: 0 0 12px;
	}
	.doc :global(h2) {
		font-size: 18px;
		margin: 32px 0 8px;
		padding-top: 12px;
		border-top: 1px solid var(--border-subtle);
		scroll-margin-top: 16px;
	}
	.doc :global(h3) {
		font-size: 15px;
		margin: 22px 0 6px;
		scroll-margin-top: 16px;
	}
	.doc :global(h4) {
		font-size: 14px;
		margin: 16px 0 4px;
		color: var(--text-secondary);
		scroll-margin-top: 16px;
	}
	.doc :global(p),
	.doc :global(ul),
	.doc :global(ol) {
		margin: 8px 0;
	}
	.doc :global(code) {
		font-family: var(--font-mono);
		font-size: 12px;
		background: var(--surface-2);
		padding: 1px 5px;
		border-radius: 4px;
		/* Une signature entière en `code` (`create_view(name, *, canvas_mode=…)`) est insécable :
		   sans ça elle impose sa largeur à toute la page dans une fenêtre étroite. */
		overflow-wrap: anywhere;
	}
	.doc :global(pre) {
		background: var(--surface-2);
		border: 1px solid var(--border-subtle);
		border-radius: 8px;
		padding: 10px 12px;
		overflow-x: auto;
	}
	.doc :global(pre code) {
		background: none;
		padding: 0;
	}
	.doc :global(table) {
		display: block;
		overflow-x: auto;
		border-collapse: collapse;
		margin: 12px 0;
		font-size: 13px;
	}
	.doc :global(th),
	.doc :global(td) {
		border: 1px solid var(--border-subtle);
		padding: 6px 10px;
		text-align: left;
		vertical-align: top;
	}
	.doc :global(th) {
		background: var(--surface-2);
	}
	.doc :global(blockquote) {
		margin: 12px 0;
		padding: 4px 14px;
		border-left: 3px solid var(--accent);
		color: var(--text-secondary);
	}
	.doc :global(a) {
		color: var(--accent);
	}
	@media (max-width: 800px) {
		.help {
			flex-direction: column;
			padding: 16px;
		}
		.toc {
			position: static;
			flex: none;
			max-height: 200px;
			width: 100%;
		}
	}
</style>
