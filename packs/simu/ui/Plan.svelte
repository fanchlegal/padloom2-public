<script lang="ts">
	// Plan de feu vu de dessus : plateau, guirlandes, éléments, faisceaux et numéros. Toucher un
	// objet le choisit (règle de `pick.ts`) ; glisser un objet le déplace (accroche, visée,
	// guirlande entière ou un de ses bouts, personnage à sa place dans la mémoire choisie) ; glisser le vide déplace le plan.
	// Molette, pincement ou − + : zoom ; *Tout voir* ou double-clic sur le vide : recadrer. Un
	// élément de la palette lâché sur le plan y est posé (`Editor.drop`).
	import { gel } from '../engine/catalog';
	import type { Editor } from './editor.svelte';
	import { choose, inFront, segDist, type Cand } from './pick';

	let { ed, shared }: { ed: Editor; shared: Map<string, string[]> } = $props();
	let svg: SVGSVGElement;
	let cw = $state(16),
		ch = $state(9);
	const c = $derived(ed.C);
	const K = 50;
	/** Cachées par *Lumières* : ni symbole, ni faisceau, ni numéro, ni prise. */
	const fxs = $derived(ed.P.fx.filter((f) => !ed.hidden.has('f' + f.id)));
	const shown = (g: { id: string }) => !ed.hidden.has('g' + g.id);

	// ---------- Cadre ----------

	/** Le cadre : centre (unités du plan) et unités par pixel. `null` : le cadre de départ. */
	type Cam = { x: number; y: number; u: number };
	let cam = $state<Cam | null>(null);
	type Box = [number, number, number, number]; // x0, z0, x1, z1, en mètres
	const grow = (b: Box, x: number, z: number, m = 0.6): Box => [
		Math.min(b[0], x - m),
		Math.min(b[1], z - m),
		Math.max(b[2], x + m),
		Math.max(b[3], z + m)
	];
	/** Le plateau avec ses étiquettes, et ce qui est accroché autour (à 1,5 m près). Avec
	 * `all`, tout : les faces en salle, les guirlandes, les éléments. */
	function bounds(all: boolean): Box {
		const { W, D } = ed.P;
		let b: Box = [-W / 2 - 1.3, -D - 0.6, W / 2 + 1.3, 0.7];
		const near = (x: number, z: number) =>
			all || (Math.abs(x) <= W / 2 + 1.5 && z >= -D - 1.5 && z <= 1.5);
		for (const f of ed.P.fx) if (near(f.x, f.z)) b = grow(b, f.x, f.z);
		for (const g of ed.P.gu)
			for (const [x, z] of [
				[g.x1, g.z1],
				[g.x2, g.z2]
			])
				if (near(x, z)) b = grow(b, x, z);
		if (all)
			for (const i of ed.P.it) {
				const p = c.pl[i.id];
				if (p?.on) b = grow(b, p.x, p.z);
			}
		return b;
	}
	const fit = (b: Box): Cam => ({
		x: ((b[0] + b[2]) / 2) * K,
		y: ((b[1] + b[3]) / 2) * K,
		u: Math.max(((b[2] - b[0]) * K) / (cw || 1), ((b[3] - b[1]) * K) / (ch || 1))
	});
	const v = $derived(cam ?? fit(bounds(false)));
	const box = $derived(`${v.x - (cw * v.u) / 2} ${v.y - (ch * v.u) / 2} ${cw * v.u} ${ch * v.u}`);
	/** Taille à l'écran : les noms et les traits fins ne grossissent pas avec le zoom. */
	const px = $derived(v.u);

	const fitAll = () => (cam = fit(bounds(true)));
	/** Zoom des boutons − +, autour du centre. */
	const step = (f: number) => {
		const r = svg.getBoundingClientRect();
		zoom(r.left + r.width / 2, r.top + r.height / 2, f);
	};

	/** Zoome de `f` (× unités par pixel) en gardant fixe le point sous (`cx`, `cy`). */
	function zoom(cx: number, cy: number, f: number) {
		const r = svg.getBoundingClientRect(),
			o = [cx - r.left - r.width / 2, cy - r.top - r.height / 2],
			u = Math.min(Math.max(v.u * f, 0.05), 4);
		cam = { x: v.x + o[0] * (v.u - u), y: v.y + o[1] * (v.u - u), u };
	}
	$effect(() => {
		// Écouteur non passif : la molette ne doit pas faire défiler la page.
		const w = (e: WheelEvent) => {
			e.preventDefault();
			zoom(e.clientX, e.clientY, Math.exp(e.deltaY * (e.ctrlKey ? 0.01 : 0.002)));
		};
		svg.addEventListener('wheel', w, { passive: false });
		return () => svg.removeEventListener('wheel', w);
	});

	const rows = $derived(
		Array.from({ length: Math.max(0, Math.ceil(ed.P.D) - 1) }, (_, i) => i + 1)
	);

	// ---------- Gestes ----------

	const SHAPE = {
		dec: 'M-15 -8H18V8H-15Z',
		led: 'M-11 -11H11V11H-11Z',
		par: 'M-13 -7L11 -11V11L-13 7Z',
		pc: 'M-12 -11H6Q16 0 6 11H-12Z'
	};
	/** Zones de prise, à la taille du symbole (unités du plan). */
	const FR = { dec: 18, led: 15, par: 14, pc: 16 };
	const END = 18; // bout d'une guirlande
	const R = (t: string) =>
		t == 'perso' ? 13 : t == 'rhino' ? 22 : t == 'table' || t == 'modele' ? 18 : 11;
	const r2 = (n: number) => Math.round(n * 100) / 100;

	/** Le point du plan sous le pointeur, en unités du plan. */
	const at = (e: MouseEvent) => {
		const r = svg.getBoundingClientRect();
		return [
			v.x + (e.clientX - r.left - r.width / 2) * v.u,
			v.y + (e.clientY - r.top - r.height / 2) * v.u
		];
	};

	function cands(x: number, y: number): Cand[] {
		const cs: Cand[] = [],
			add = (k: string, o: string, d: number) => cs.push({ k, o, d, front: inFront(ed.time, k) });
		for (const i of ed.P.it) {
			const p = c.pl[i.id];
			if (p?.on) add('i' + i.id, 'i' + i.id, Math.hypot(x - p.x * K, y - p.z * K) / (R(i.t) + 4));
		}
		for (const f of fxs) {
			add('f' + f.id, 'f' + f.id, Math.hypot(x - f.x * K, y - f.z * K) / FR[f.t]);
			if (f.id === ed.sF) add('t' + f.id, 'f' + f.id, Math.hypot(x - f.tx * K, y - f.tz * K) / 16);
		}
		ed.P.gu.forEach((g, gi) => {
			if (!shown(g)) return;
			add('g' + gi, 'g' + gi, segDist(x, y, g.x1 * K, g.z1 * K, g.x2 * K, g.z2 * K) / 10);
			if (!gOn(gi)) return;
			add(`e${gi}:1`, 'g' + gi, Math.hypot(x - g.x1 * K, y - g.z1 * K) / END);
			add(`e${gi}:2`, 'g' + gi, Math.hypot(x - g.x2 * K, y - g.z2 * K) / END);
		});
		return cs;
	}

	const pts = new Map<number, [number, number]>();
	let g0: {
		k: string | null; // prise attrapée ; null : le vide (déplacer le plan)
		next: string | null;
		x: number;
		y: number;
		mv: number;
		cam: Cam;
		pin?: number;
		gs?: number[];
	} | null = null;
	let lastVoid = 0;

	function down(e: PointerEvent) {
		svg.setPointerCapture(e.pointerId);
		pts.set(e.pointerId, [e.clientX, e.clientY]);
		if (pts.size == 2 && g0) {
			const [a, b] = [...pts.values()];
			g0 = { ...g0, k: null, cam: { ...v }, pin: Math.hypot(a[0] - b[0], a[1] - b[1]) };
			return;
		}
		const [x, y] = at(e),
			r = choose(cands(x, y), ed.held);
		if (r?.fresh) ed.choose(r.grab.o);
		g0 = {
			k: r?.grab.k ?? null,
			next: r?.next?.o ?? null,
			x: e.clientX,
			y: e.clientY,
			mv: 0,
			cam: { ...v }
		};
		if (r?.grab.k[0] == 'g') {
			const g = ed.P.gu[+r.grab.k.slice(1)];
			g0.gs = [g.x1, g.z1, g.x2, g.z2];
		}
		if (!r) {
			if (e.timeStamp - lastVoid < 350) fitAll();
			lastVoid = e.timeStamp;
		}
	}

	function move(e: PointerEvent) {
		if (!g0 || !pts.has(e.pointerId)) return;
		pts.set(e.pointerId, [e.clientX, e.clientY]);
		g0.mv = Math.max(g0.mv, Math.hypot(e.clientX - g0.x, e.clientY - g0.y));
		if (g0.pin) {
			if (pts.size < 2) return;
			const [a, b] = [...pts.values()],
				d = Math.hypot(a[0] - b[0], a[1] - b[1]);
			zoom((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, g0.pin / d);
			g0.pin = d;
			return;
		}
		if (g0.mv < 4) return;
		if (!g0.k || !ed.moves(g0.k)) {
			cam = {
				...g0.cam,
				x: g0.cam.x - (e.clientX - g0.x) * v.u,
				y: g0.cam.y - (e.clientY - g0.y) * v.u
			};
			return;
		}
		const [x, z] = at(e).map((n) => r2(n / K)),
			n = parseInt(g0.k.slice(1));
		if (g0.k[0] == 'i') {
			const p = c.pl[n];
			p.x = x;
			p.z = z;
		} else if (g0.k[0] == 'e') {
			// Un bout de la guirlande : l'autre ne bouge pas, elle s'allonge ou se raccourcit.
			Object.assign(ed.P.gu[n], g0.k.endsWith('1') ? { x1: x, z1: z } : { x2: x, z2: z });
		} else if (g0.k[0] == 'g') {
			// La guirlande suit le pointeur, ses deux accroches ensemble.
			const g = ed.P.gu[n],
				[x1, z1, x2, z2] = g0.gs!,
				dx = ((e.clientX - g0.x) * v.u) / K,
				dz = ((e.clientY - g0.y) * v.u) / K;
			Object.assign(g, { x1: r2(x1 + dx), z1: r2(z1 + dz), x2: r2(x2 + dx), z2: r2(z2 + dz) });
		} else {
			const f = ed.P.fx.find((f) => f.id === n)!;
			if (g0.k[0] == 'f') {
				f.x = x;
				f.z = z;
			} else {
				f.tx = x;
				f.tz = z;
			}
		}
	}

	function up(e: PointerEvent) {
		pts.delete(e.pointerId);
		if (g0 && !g0.pin && g0.mv < 4) {
			if (g0.next) ed.choose(g0.next);
			else if (!g0.k) {
				ed.sF = ed.sI = null;
				ed.got = null;
			}
		}
		if (!pts.size) g0 = null;
	}
	const gOn = (gi: number) => ed.held === 'g' + gi;

	function dropped(e: DragEvent) {
		e.preventDefault();
		const [x, y] = at(e);
		ed.drop([r2(x / K), r2(y / K)]);
	}
</script>

<!-- Adresse partagée avec un autre appareil. -->
{#snippet warn(x: number, y: number)}
	<circle cx={x} cy={y} r="5" style:fill="var(--red)" style:stroke="var(--bg)" stroke-width="1.5" />
{/snippet}

{#snippet fixtures()}
	{#each fxs as f (f.id)}
		{@const l = (c.lv[f.id] || 0) / 100}
		{@const on = f.id === ed.sF}
		{@const a = Math.atan2(f.tz - f.z, f.tx - f.x)}
		{@const dl = Math.hypot(f.tx - f.x, f.tz - f.z)}
		{@const b = (f.a * Math.PI) / 360}
		{@const e = (q: number) =>
			`${(f.x + Math.cos(a + q) * dl) * K} ${(f.z + Math.sin(a + q) * dl) * K}`}
		{#if l || on}
			<path
				d="M{f.x * K} {f.z * K}L{e(-b)}L{e(b)}Z"
				fill={f.t == 'led' ? c.co[f.id] || '#ffffff' : gel(f.g)[2]}
				fill-opacity={0.15 + 0.35 * l}
				style:stroke="var(--border-visible)"
				stroke-width=".7"
			/>
		{/if}
		{#if on}
			<line
				x1={f.x * K}
				y1={f.z * K}
				x2={f.tx * K}
				y2={f.tz * K}
				style:stroke="var(--accent)"
				stroke-width="2"
				stroke-dasharray="6 5"
			/>
			<g transform="translate({f.tx * K} {f.tz * K})" style="cursor:grab">
				<circle r="10" fill="none" style:stroke="var(--accent)" stroke-width="3" />
				<path d="M-16 0H16M0 -16V16" style:stroke="var(--accent)" stroke-width="2" />
			</g>
		{/if}
		<g transform="translate({f.x * K} {f.z * K})" style="cursor:grab">
			<g transform="rotate({a * 57.3})">
				<path
					d={SHAPE[f.t]}
					style:fill={on ? 'var(--accent)' : l ? 'var(--surface-3)' : 'var(--surface-2)'}
					style:stroke={on ? 'var(--accent)' : 'var(--text-secondary)'}
				/>
			</g>
			<text
				text-anchor="middle"
				dominant-baseline="central"
				font-size="14"
				font-weight="700"
				style:fill={on ? 'var(--on-accent)' : 'var(--text-primary)'}>{f.id}</text
			>
			{#if shared.has('f' + f.id)}{@render warn(14, -14)}{/if}
		</g>
	{/each}
{/snippet}

<svg
	bind:this={svg}
	bind:clientWidth={cw}
	bind:clientHeight={ch}
	viewBox={box}
	role="img"
	aria-label="Plan de feu"
	onpointerdown={down}
	onpointermove={move}
	onpointerup={up}
	onpointercancel={up}
	ondragover={(e) => e.preventDefault()}
	ondrop={dropped}
	style:font-family="var(--font-ui)"
>
	<rect
		x={-ed.P.W * 25}
		y={-ed.P.D * K}
		width={ed.P.W * K}
		height={ed.P.D * K}
		style:fill="var(--surface-1)"
		style:stroke="var(--text-hint)"
		stroke-width="3"
	/>
	<text
		x="0"
		y={0.35 * K}
		font-size={15 * px}
		style:fill="var(--text-hint)"
		text-anchor="middle"
		dominant-baseline="central">SALLE</text
	>
	<text
		x={(-ed.P.W / 2 - 0.7) * K}
		y={(-ed.P.D / 2) * K}
		font-size={15 * px}
		style:fill="var(--text-hint)"
		text-anchor="middle">JARDIN</text
	>
	<text
		x={(ed.P.W / 2 + 0.7) * K}
		y={(-ed.P.D / 2) * K}
		font-size={15 * px}
		style:fill="var(--text-hint)"
		text-anchor="middle">COUR</text
	>
	{#each rows as i (i)}
		<line
			x1={(-ed.P.W / 2) * K}
			y1={-i * K}
			x2={(ed.P.W / 2) * K}
			y2={-i * K}
			style:stroke="var(--border-subtle)"
		/>
	{/each}
	{#each ed.P.gu as g, gi (g.id)}
		<!-- Une pastille par ampoule : le plan suit leur nombre. -->
		{#if shown(g)}
			<g style:fill={gOn(gi) ? 'var(--accent)' : 'var(--orange)'} style="cursor:grab">
				{#each { length: g.nb }, i (i)}
					{@const t = (i + 0.5) / g.nb}
					<circle
						cx={(g.x1 + (g.x2 - g.x1) * t) * K}
						cy={(g.z1 + (g.z2 - g.z1) * t) * K}
						r={gOn(gi) ? 4 : 3}
					/>
				{/each}
			</g>
			{#if gOn(gi)}
				{#each [[g.x1, g.z1], [g.x2, g.z2]] as [x, z], k (k)}
					<circle
						cx={x * K}
						cy={z * K}
						r="9"
						style:fill="var(--surface-1)"
						style:stroke="var(--accent)"
						stroke-width="3"
						style="cursor:grab"
					/>
				{/each}
			{/if}
			{#if shared.has('g' + g.id)}
				<g transform="translate({g.x1 * K} {g.z1 * K})">{@render warn(-12, -12)}</g>
			{/if}
		{/if}
	{/each}
	{#each ed.P.it as i (i.id)}
		{@const p = c.pl[i.id]}
		{@const on = i.id === ed.sI}
		{#if p?.on}
			<g transform="translate({p.x * K} {p.z * K})" style="cursor:grab">
				{#if i.t == 'perso'}
					<circle
						r={R(i.t)}
						fill={i.c1}
						style:stroke={on ? 'var(--accent)' : 'var(--bg)'}
						stroke-width={on ? 3 : 1}
					/>
				{:else}
					<rect
						x={-R(i.t)}
						y={-R(i.t)}
						width={2 * R(i.t)}
						height={2 * R(i.t)}
						rx="3"
						transform="rotate({-p.r})"
						fill={i.c1}
						style:stroke={on ? 'var(--accent)' : 'var(--bg)'}
						stroke-width={on ? 3 : 1}
					/>
				{/if}
				<path
					d="M0 0L0 {R(i.t) + 9}"
					transform="rotate({-p.r})"
					style:stroke="var(--text-primary)"
					stroke-width="2"
				/>
				<text
					y={-R(i.t) - 4 * px}
					text-anchor="middle"
					font-size={13 * px}
					style:fill="var(--text-secondary)">{i.n}</text
				>
			</g>
		{/if}
	{/each}
	{@render fixtures()}
</svg>
<div class="zoom">
	<button class="btn" aria-label="Dézoomer" onclick={() => step(1.25)}>−</button>
	<button class="btn" aria-label="Zoomer" onclick={() => step(0.8)}>+</button>
	<button class="btn" onclick={fitAll}>Tout voir</button>
</div>

<style>
	svg {
		background: var(--surface-2);
		touch-action: none;
		user-select: none;
	}
	.zoom {
		position: absolute;
		right: 10px;
		bottom: 10px;
		display: flex;
		gap: 4px;
	}
	.zoom .btn {
		padding: 6px 12px;
		border-color: var(--border-visible);
		background: color-mix(in srgb, var(--bg) 85%, transparent);
		color: var(--text-primary);
	}
</style>
