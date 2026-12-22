<script lang="ts">
	import type {
		CanvasMode,
		FreeCanvasConfig,
		FreeLayout,
		GridCanvasConfig,
		Widget
	} from '$lib/types';
	import type { LiveState } from '$lib/widgets/contract';
	import { widgetOf } from '$lib/widgets/registry';
	import WidgetRenderer from './WidgetRenderer.svelte';

	let {
		config,
		mode = 'grid',
		widgets,
		flashedIds,
		liveFor,
		onTrigger,
		onChange
	}: {
		config: GridCanvasConfig | FreeCanvasConfig;
		/** 'grid' : des cases. 'free' : des pixels, chevauchement permis. */
		mode?: CanvasMode;
		widgets: Widget[];
		flashedIds: Set<number>;
		/** L'état live vu par un widget : la part partagée (audio, DMX, séquences) plus la
		 *  sienne (sa valeur, sa couleur, sa dernière commande). */
		liveFor: (widgetId: number) => LiveState;
		onTrigger: (widgetId: number) => void;
		onChange: (widgetId: number, payload: Record<string, unknown>) => void;
	} = $props();

	// Comment traiter un widget (clic, drag, autonome, décoratif) est déclaré par le widget
	// lui-même (`meta.interaction`, cf. lib/widgets/contract.ts) — plus trois ensembles de
	// sortes écrits en dur ici, qu'il fallait penser à compléter à chaque nouveau widget.
	const interactionOf = (widget: Widget) => widgetOf(widget.kind)?.meta.interaction ?? 'trigger';

	function span(widget: Widget): { col: number; row: number; colspan: number; rowspan: number } {
		const layout = widget.layout as {
			col?: number;
			row?: number;
			colspan?: number;
			rowspan?: number;
		};
		return {
			col: layout.col ?? 0,
			row: layout.row ?? 0,
			colspan: layout.colspan ?? 1,
			rowspan: layout.rowspan ?? 1
		};
	}

	function occupies(widget: Widget, col: number, row: number): boolean {
		const s = span(widget);
		return col >= s.col && col < s.col + s.colspan && row >= s.row && row < s.row + s.rowspan;
	}

	function widgetOrigin(col: number, row: number): Widget | undefined {
		return widgets.find((w) => {
			const s = span(w);
			return s.col === col && s.row === row;
		});
	}

	function isCovered(col: number, row: number): boolean {
		return widgets.some((w) => occupies(w, col, row) && !widgetOrigin(col, row));
	}

	// Sur mobile, la grille (dimensionnée en px fixes, réglés pour un usage à la
	// souris) laisse souvent beaucoup d'espace mort autour d'elle une fois
	// centrée dans le viewport — mise à l'échelle pour occuper le maximum
	// d'écran disponible. Jamais sur desktop (`isNarrowViewport` reste `false`)
	// pour ne pas changer un rendu déjà réglé/testé en conditions réelles (cf.
	// .dev/TASKS.md UI-01 : le Player est hors-scope des refontes visuelles
	// génériques, justement pour ne pas risquer une régression en direct).
	let isNarrowViewport = $state(false);
	let availWidth = $state(0);
	let availHeight = $state(0);

	$effect(() => {
		// Un téléphone en paysage est souvent plus large que 768px (ex. 812px) —
		// se baser sur la plus petite des deux dimensions plutôt que juste la
		// largeur, pour détecter un mobile dans les deux orientations sans
		// jamais confondre avec une fenêtre desktop réduite (rarement petite
		// sur ses DEUX axes à la fois).
		const update = () =>
			(isNarrowViewport = Math.min(window.innerWidth, window.innerHeight) <= 600);
		update();
		window.addEventListener('resize', update);
		return () => window.removeEventListener('resize', update);
	});

	const grid = $derived(config as GridCanvasConfig);
	const free = $derived(config as FreeCanvasConfig);
	const naturalWidth = $derived(
		mode === 'free' ? free.width : grid.cols * grid.cell_size + (grid.cols - 1) * grid.gap
	);
	const naturalHeight = $derived(
		mode === 'free' ? free.height : grid.rows * grid.cell_size + (grid.rows - 1) * grid.gap
	);

	const boxOf = (widget: Widget): FreeLayout => {
		const l = widget.layout as Partial<FreeLayout>;
		return { x: l.x ?? 0, y: l.y ?? 0, w: l.w ?? 96, h: l.h ?? 96 };
	};
	const scale = $derived(
		isNarrowViewport && availWidth > 0 && availHeight > 0 && naturalWidth > 0 && naturalHeight > 0
			? Math.min(availWidth / naturalWidth, availHeight / naturalHeight)
			: 1
	);
</script>

{#snippet placed(widget: Widget)}
	{@const interaction = interactionOf(widget)}
	{#if interaction === 'static'}
		<div class="placed static">
			<WidgetRenderer {widget} live={liveFor(widget.id)} />
		</div>
	{:else if interaction === 'autonomous'}
		<div class="placed" class:flash={flashedIds.has(widget.id)}>
			<WidgetRenderer
				{widget}
				interactive
				live={liveFor(widget.id)}
				onTrigger={() => onTrigger(widget.id)}
			/>
		</div>
	{:else if interaction === 'continuous'}
		<div class="placed" class:flash={flashedIds.has(widget.id)}>
			<WidgetRenderer
				{widget}
				interactive
				live={liveFor(widget.id)}
				onChange={(payload) => onChange(widget.id, payload)}
			/>
		</div>
	{:else}
		<button
			type="button"
			class="placed"
			class:flash={flashedIds.has(widget.id)}
			onclick={() => onTrigger(widget.id)}
		>
			<WidgetRenderer {widget} live={liveFor(widget.id)} />
		</button>
	{/if}
{/snippet}

<div
	class="scale-wrapper"
	class:shrunk={scale < 1}
	bind:clientWidth={availWidth}
	bind:clientHeight={availHeight}
>
	{#if mode === 'free'}
		<!-- Les widgets sont dans l'ordre de création : le dernier posé passe devant. -->
		<div
			class="surface"
			style:width="{naturalWidth}px"
			style:height="{naturalHeight}px"
			style:transform="scale({scale})"
		>
			{#each widgets as widget (widget.id)}
				{@const b = boxOf(widget)}
				<div
					class="spot"
					class:through={interactionOf(widget) === 'static'}
					style:left="{b.x}px"
					style:top="{b.y}px"
					style:width="{b.w}px"
					style:height="{b.h}px"
				>
					{@render placed(widget)}
				</div>
			{/each}
		</div>
	{:else}
		<div
			class="grid"
			style:grid-template-columns="repeat({grid.cols}, {grid.cell_size}px)"
			style:grid-template-rows="repeat({grid.rows}, {grid.cell_size}px)"
			style:gap="{grid.gap}px"
			style:transform="scale({scale})"
		>
			{#each Array(grid.rows) as _, row (row)}
				{#each Array(grid.cols) as _, col (col)}
					{#if !isCovered(col, row)}
						{@const widget = widgetOrigin(col, row)}
						{@const s = widget ? span(widget) : { colspan: 1, rowspan: 1 }}
						<div
							class="cell"
							style:grid-column="{col + 1} / span {s.colspan}"
							style:grid-row="{row + 1} / span {s.rowspan}"
						>
							{#if widget}
								{@render placed(widget)}
							{/if}
						</div>
					{/if}
				{/each}
			{/each}
		</div>
	{/if}
</div>

<style>
	.scale-wrapper {
		width: 100%;
		height: 100%;
		display: flex;
		/* `safe` : ce qui dépasse déborde en bas et à droite, où on peut défiler. Centré, le haut et la
		   gauche seraient hors d'atteinte (BUG-092). */
		align-items: safe center;
		justify-content: safe center;
	}
	/* Réduite par `scale`, la surface tient à l'écran mais garde sa taille d'origine dans la page :
	   elle « dépasse » sans dépasser, et se réduit autour de son centre. Ne pas la décaler. */
	.scale-wrapper.shrunk {
		align-items: center;
		justify-content: center;
	}
	.grid {
		display: grid;
		flex-shrink: 0;
	}
	/* Mode libre : une surface en pixels, un widget par boîte absolue. Ni `opacity` ni
	   `filter` ici — ça isolerait le `mix-blend-mode` des widgets qui s'additionnent. */
	.surface {
		position: relative;
		flex-shrink: 0;
	}
	.spot {
		position: absolute;
	}
	/* En mode libre les boîtes se chevauchent, et celle du dessus capte les clics. Un widget
	   `static` n'a par contrat aucune interaction : il laisse donc passer le pointeur, sinon
	   un faisceau posé au-dessus d'un pad l'empêcherait d'être appuyé. */
	.spot.through {
		pointer-events: none;
	}
	.cell {
		position: relative;
	}
	.placed {
		all: unset;
		position: absolute;
		inset: 0;
		cursor: pointer;
		border-radius: 8px;
	}
	.placed.static {
		cursor: default;
	}
	.placed.flash {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
	}
</style>
