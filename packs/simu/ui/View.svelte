<script lang="ts">
	// L'image 3D et ses gestes : tourner autour du plateau (un doigt), rapprocher (pincer ou
	// molette), toucher un projecteur, une ampoule ou un élément pour le choisir (quel que soit
	// le temps, règle de `pick.ts`). Glisser un projecteur le vise sur le sol ou le fond ; partir
	// d'un personnage, du décor ou du vide tourne la caméra (on les place par l'inspecteur). Un
	// élément de la palette lâché ici prend sa place de départ, à régler sur le plan. Les repères (numéros, visée, sélection) sont dessinés par-dessus,
	// dans un second canvas. Plan | Vue 3D, dans la barre de la page, bascule vers le plan.
	import { onMount, untrack } from 'svelte';
	import { Renderer, camM } from '../engine/renderer';
	import { cl, inv, mad, nrm, sub, type Mat } from '../engine/math';
	import { bulbPos } from '../engine/scene';
	import type { Project, Vec3 } from '../engine/types';
	import { simuApi } from '../api';
	import type { Editor } from './editor.svelte';
	import { dark } from './cues';
	import Lights from './Lights.svelte';
	import Plan from './Plan.svelte';
	import { choose, inFront, type Cand } from './pick';

	// `shared` : les appareils dont l'adresse est partagée (`f7`, `gA`), pastillés sur le plan.
	let {
		ed,
		renderer = $bindable(null),
		shared = new Map()
	}: { ed: Editor; renderer: Renderer | null; shared?: Map<string, string[]> } = $props();

	let view: HTMLDivElement;
	let canvas: HTMLCanvasElement;
	let ov: HTMLCanvasElement;
	let msg = $state('');
	/** Le moteur se prépare : plus d'une seconde pendant laquelle la page ne répond pas. */
	let preparing = $state(true);

	/** Ce qui oblige à reconstruire les maillages : salle, fond, accroche des guirlandes. */
	const shapeKey = (P: Project) =>
		JSON.stringify([
			P.W,
			P.D,
			P.H,
			P.fond,
			P.gu.map((g) => [g.id, g.nb, g.x1, g.y1, g.z1, g.x2, g.y2, g.z2, g.fl])
		]);
	let shape = '';
	/** Ce qui était à l'image au dernier passage : s'il n'a pas bougé, on ne la recalcule pas. */
	let drawn = '';

	onMount(() => {
		// Laisser au navigateur le temps d'afficher le message d'attente avant de le bloquer.
		let stop = () => {};
		const t = setTimeout(() => {
			stop = prepare() ?? stop;
			preparing = false;
		}, 50);
		return () => {
			clearTimeout(t);
			stop();
		};
	});

	function prepare(): (() => void) | undefined {
		let r: Renderer;
		try {
			r = renderer = new Renderer(canvas);
		} catch (e) {
			msg = (e as Error).message + ' Le plan de feu reste utilisable.';
			return;
		}
		const resize = new ResizeObserver(() => {
			r.fit(view.getBoundingClientRect().width);
			r.touch();
			overlay();
		});
		resize.observe(view);
		r.start();
		// Sert à comparer l'image à l'image témoin (`engine/temoin/verifier.mjs`).
		if (import.meta.env.DEV) (window as unknown as { __simu: Renderer }).__simu = r;
		const lost = (e: Event) => {
			e.preventDefault();
			msg = 'L’affichage 3D s’est arrêté. Recharge la page : ton projet est enregistré.';
		};
		canvas.addEventListener('webglcontextlost', lost);
		return () => {
			resize.disconnect();
			canvas.removeEventListener('webglcontextlost', lost);
			r.destroy();
			renderer = null;
		};
	}

	// Le moteur lit le même projet que l'éditeur : à chaque changement, il recalcule l'image. À un
	// vrai changement seulement : recalculer repart d'une image granuleuse, et cet effet passe
	// aussi pour un simple choix d'objet ou une relecture du patch qui n'a rien changé (BUG-089).
	$effect(() => {
		const r = renderer;
		if (!r || !ed.P) return;
		const j = JSON.stringify(ed.P);
		const cur = ed.cur,
			solo = ed.solo,
			v = JSON.stringify(ed.V);
		ed.time;
		ed.sF;
		ed.sI;
		ed.sG;
		ed.got;
		[...ed.sB];
		const off = [...ed.off];
		untrack(() => {
			// Le moteur dessine `P.cues[cur]` ; avec des lumières éteintes pour regarder, un projet
			// dont le seul tableau est une copie du tableau (`dark`). Les exports passent leur
			// tableau à `shot` : ils n'en voient rien.
			const one = off.length ? ed.C : null;
			r.P = one ? { ...ed.P, cues: [dark(one, off)] } : ed.P;
			r.V = ed.V;
			r.cur = one ? 0 : cl(cur, 0, ed.P.cues.length - 1);
			r.solo = solo;
			const k = shapeKey(ed.P);
			if (k !== shape) {
				shape = k;
				r.rebuild();
			}
			const now = JSON.stringify([v, cur, solo, off]) + j;
			if (now !== drawn) {
				drawn = now;
				r.touch();
				const pid = ed.pid;
				r.need(ed.P, (m) => simuApi.readModel(pid, m)).catch((e) => (msg = e.message));
			}
			ed.changed(j);
			overlay();
		});
	});

	// ---------- Repères ----------

	const proj = (p: Vec3, m: Mat, w: number, h: number) => {
		const q = [0, 1, 3].map((r) => m[r] * p[0] + m[4 + r] * p[1] + m[8 + r] * p[2] + m[12 + r]);
		return q[2] <= 0
			? null
			: [((q[0] / q[2]) * 0.5 + 0.5) * w, (0.5 - (q[1] / q[2]) * 0.5) * h, q[2]];
	};

	function overlay() {
		if (!ov || !ed.P || ed.plan) return;
		const r = ov.getBoundingClientRect(),
			d = devicePixelRatio || 1;
		ov.width = r.width * d;
		ov.height = r.height * d;
		const x = ov.getContext('2d')!;
		x.scale(d, d);
		// Les couleurs du thème (un canvas ne lit pas les variables CSS lui-même).
		const css = getComputedStyle(ov),
			ac = css.getPropertyValue('--accent').trim(),
			onAc = css.getPropertyValue('--on-accent').trim(),
			font = css.getPropertyValue('--font-ui').trim();
		const m = camM(ed.V).vp,
			pj = (p: Vec3) => proj(p, m, r.width, r.height),
			lab = (q: number[], t: number, on: boolean) => {
				x.beginPath();
				x.arc(q[0], q[1], on ? 12 : 10, 0, 7);
				x.fillStyle = on ? ac : '#000a';
				x.fill();
				x.strokeStyle = '#fff9';
				x.lineWidth = 1;
				x.stroke();
				x.fillStyle = on ? onAc : '#fff';
				x.font = '600 12px ' + font;
				x.textAlign = 'center';
				x.textBaseline = 'middle';
				x.fillText(String(t), q[0], q[1] + 0.5);
			};
		if (ed.sF != null)
			for (const f of ed.P.fx) {
				const a = pj([f.x, f.y, f.z]);
				if (f.id === ed.sF) {
					const b = pj([f.tx, f.ty, f.tz]);
					if (b) {
						x.strokeStyle = ac;
						x.lineWidth = 2;
						if (a) {
							x.setLineDash([5, 5]);
							x.beginPath();
							x.moveTo(a[0], a[1]);
							x.lineTo(b[0], b[1]);
							x.stroke();
							x.setLineDash([]);
						}
						x.beginPath();
						x.arc(b[0], b[1], 9, 0, 7);
						x.moveTo(b[0] - 14, b[1]);
						x.lineTo(b[0] + 14, b[1]);
						x.moveTo(b[0], b[1] - 14);
						x.lineTo(b[0], b[1] + 14);
						x.stroke();
					}
				}
				if (a) lab(a, f.id, f.id === ed.sF);
			}
		if (ed.sB.size) {
			const g = ed.P.gu[ed.sG];
			if (g)
				bulbPos(g).forEach((p, i) => {
					if (!ed.sB.has(i)) return;
					const q = pj(p);
					if (q) {
						x.beginPath();
						x.arc(q[0], q[1], 9, 0, 7);
						x.strokeStyle = ac;
						x.lineWidth = 2;
						x.stroke();
					}
				});
		}
		if (ed.sI != null) {
			const p = ed.C.pl[ed.sI];
			const q = p?.on && pj([p.x, p.y, p.z]);
			if (q) {
				x.beginPath();
				x.ellipse(q[0], q[1], 28, 9, 0, 0, 7);
				x.strokeStyle = ac;
				x.lineWidth = 2;
				x.stroke();
			}
		}
	}

	// ---------- Gestes ----------

	interface Ray {
		o: Vec3;
		d: Vec3;
		x: number;
		y: number;
		w: number;
		h: number;
		m: Mat;
	}

	function ray(ev: MouseEvent): Ray {
		const r = ov.getBoundingClientRect(),
			c = camM(ed.V),
			i = inv(c.vp),
			n = [
				((ev.clientX - r.left) / r.width) * 2 - 1,
				1 - ((ev.clientY - r.top) / r.height) * 2,
				1,
				1
			],
			h = [0, 1, 2, 3].map(
				(k) => i[k] * n[0] + i[4 + k] * n[1] + i[8 + k] * n[2] + i[12 + k] * n[3]
			);
		return {
			o: c.e,
			d: nrm(
				sub(
					h.slice(0, 3).map((v) => v / h[3]),
					c.e
				)
			),
			x: ev.clientX - r.left,
			y: ev.clientY - r.top,
			w: r.width,
			h: r.height,
			m: c.vp
		};
	}
	const floorHit = (q: Ray, y = 0): Vec3 | null =>
		q.d[1] >= -0.001 ? null : mad(q.o, q.d, (y - q.o[1]) / q.d[1]);
	const r2 = (v: number) => Math.round(v * 100) / 100;

	/** Ce qui est sous le pointeur, quel que soit l'onglet (règle de `pick.ts`). Une ampoule
	 * `b<guirlande>:<ampoule>` n'est jamais « l'objet choisi » : la toucher l'ajoute ou la retire. */
	function pick(q: Ray) {
		const cs: Cand[] = [];
		const t = (p: Vec3, r: number, k: string) => {
			const s = proj(p, q.m, q.w, q.h);
			if (s)
				cs.push({ k, o: k, d: Math.hypot(s[0] - q.x, s[1] - q.y) / r, front: inFront(ed.time, k) });
		};
		ed.P.gu.forEach((g, gi) => bulbPos(g).forEach((p, i) => t(p, 18, `b${gi}:${i}`)));
		for (const f of ed.P.fx) t([f.x, f.y, f.z], 24, 'f' + f.id);
		for (const i of ed.P.it) {
			const p = ed.C.pl[i.id];
			if (p?.on) t([p.x, p.y + (renderer?.mid(i) ?? 0.5), p.z], q.w * 0.055, 'i' + i.id);
		}
		return choose(cs, ed.held);
	}

	/** Vise le point touché : le sol, ou le fond si le sol est derrière lui. */
	function aimAt(q: Ray) {
		const f = ed.F;
		if (!f) return;
		let p = floorHit(q);
		const b = mad(q.o, q.d, (-ed.P.D - q.o[2]) / q.d[2]);
		if (!p || p[2] < -ed.P.D) p = b;
		f.tx = r2(p[0]);
		f.ty = Math.max(0, r2(p[1]));
		f.tz = r2(p[2]);
	}

	const pts = new Map<number, [number, number]>();
	let g0: {
		v: typeof ed.V;
		x: number;
		y: number;
		mv: number;
		hit: ReturnType<typeof pick>;
		aim?: boolean;
		pin?: number;
	} | null = null;

	function down(e: PointerEvent) {
		view.setPointerCapture(e.pointerId);
		pts.set(e.pointerId, [e.clientX, e.clientY]);
		g0 = { v: { ...ed.V }, x: e.clientX, y: e.clientY, mv: 0, hit: pick(ray(e)) };
		const k = g0.hit?.grab.k ?? '';
		g0.aim = k[0] == 'f' && ed.moves(k);
		if (pts.size == 2) {
			const [a, b] = [...pts.values()];
			g0.pin = Math.hypot(a[0] - b[0], a[1] - b[1]);
		}
	}

	function move(e: PointerEvent) {
		if (!g0 || !pts.has(e.pointerId)) return;
		pts.set(e.pointerId, [e.clientX, e.clientY]);
		const dx = e.clientX - g0.x,
			dy = e.clientY - g0.y;
		g0.mv = Math.max(g0.mv, Math.hypot(dx, dy));
		if (g0.mv < 6) return;
		if (g0.aim && pts.size == 1) {
			const k = g0.hit!.grab.k;
			if (ed.held !== k) ed.choose(k);
			return aimAt(ray(e));
		}
		if (pts.size == 2 && g0.pin) {
			const [a, b] = [...pts.values()];
			ed.V.d = cl((g0.v.d * g0.pin) / Math.hypot(a[0] - b[0], a[1] - b[1]), 3, 18);
		} else if (pts.size == 1 && !g0.pin) {
			ed.V.az = cl(g0.v.az - dx * 0.2, -75, 75);
			ed.V.el = cl(g0.v.el + dy * 0.15, -10, 70);
		}
	}

	function end(e: PointerEvent) {
		if (!g0) return;
		pts.delete(e.pointerId);
		const h = g0.hit;
		if (!g0.pin && g0.mv < 6) {
			// Premier clic : l'objet touché ; re-clic sur l'objet choisi : le suivant dessous.
			const k = h && (h.fresh ? h.grab.k : h.next?.o);
			if (!h) {
				ed.sF = ed.sI = null;
				ed.got = null;
			} else if (k?.[0] == 'b') {
				const [gi, i] = k.slice(1).split(':').map(Number);
				ed.choose('g' + gi);
				if (ed.sB.has(i)) ed.sB.delete(i);
				else ed.sB.add(i);
			} else if (k) ed.choose(k);
		}
		if (!pts.size) g0 = null;
	}

	function dropped(e: DragEvent) {
		if (ed.plan) return; // le plan pose lui-même
		e.preventDefault();
		ed.drop(); // en perspective, le point visé tombe vite loin derrière la scène
	}

	function wheel(e: WheelEvent) {
		e.preventDefault();
		ed.V.d = cl(ed.V.d * (1 + e.deltaY * 0.001), 3, 18);
	}
</script>

<div
	class="view"
	role="application"
	aria-label="Vue 3D du plateau"
	class:pl={ed.plan}
	bind:this={view}
	onpointerdown={(e) => !ed.plan && down(e)}
	onpointermove={(e) => !ed.plan && move(e)}
	onpointerup={end}
	onpointercancel={end}
	onwheel={(e) => !ed.plan && wheel(e)}
	ondragover={(e) => e.preventDefault()}
	ondrop={dropped}
>
	<canvas bind:this={canvas}></canvas>
	<canvas class="ov" bind:this={ov} hidden={ed.plan}></canvas>
	{#if ed.plan}
		<Plan {ed} {shared} />
		<Lights
			{ed}
			set={ed.hidden}
			clear="Tout afficher"
			fill="Tout cacher"
			onchange={() => ed.keepHidden()}
		/>
	{:else}
		<Lights {ed} set={ed.off} clear="Tout rallumer" />
	{/if}
	{#if preparing}<div class="prep" role="status"><span>Préparation de la 3D…</span></div>{/if}
	<div class="msg">{msg}</div>
</div>

<style>
	.view {
		position: relative;
		width: 100%;
		aspect-ratio: 16/9;
		overflow: hidden;
		touch-action: none;
		background: var(--surface-2);
	}
	@media (max-width: 899px) {
		.view.pl {
			aspect-ratio: 1;
		}
	}
	canvas,
	.view :global(svg) {
		position: absolute;
		inset: 0;
		width: 100%;
		height: 100%;
		display: block;
	}
	.ov {
		pointer-events: none;
	}
	.prep {
		position: absolute;
		inset: 0;
		display: grid;
		place-items: center;
		pointer-events: none;
	}
	.prep span {
		padding: 10px 18px;
		border-radius: 10px;
		background: color-mix(in srgb, var(--bg) 85%, transparent);
		color: var(--text-primary);
		font-size: 14px;
	}
	.msg {
		position: absolute;
		inset: auto 8px 8px;
		color: var(--text-secondary);
		font-size: 13px;
		pointer-events: none;
	}
</style>
