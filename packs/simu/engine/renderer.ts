// Le moteur de rendu : reçoit un projet et un tableau, dessine dans un canvas WebGL2.
// Ne connaît ni Svelte ni l'API de padloom2.
//
// Principe (repris du prototype) : la scène est dessinée une fois (couleurs, normales,
// profondeur), puis chaque projecteur allumé ajoute sa lumière avec sa carte d'ombre et son
// faisceau dans le brouillard ; ampoules et rebonds s'ajoutent en une passe ; les images
// successives, décalées d'une fraction de pixel et d'une fraction de lentille, sont moyennées
// pour adoucir les ombres ; enfin halo, exposition et conversion des couleurs.

import { BACK, BC, FLOOR, T } from './catalog';
import { parseGlb } from './glb';
import { fbo, prog, tex, type Prog, type Uniforms } from './gpu';
import { resolve, type Levels } from './levels';
import { Scene, bulbPos, type Obj } from './scene';
import {
	basis,
	cl,
	dot,
	hal,
	inv,
	lin,
	look,
	mad,
	mul,
	nrm,
	persp,
	place,
	sub,
	tung,
	type Mat
} from './math';
import { SH } from './shaders';
import type { Camera, Cue, Item, Project, Vec3 } from './types';

export type { Levels };

interface Target {
	t: WebGLTexture;
	f: WebGLFramebuffer;
	w: number;
	h: number;
}
const SM = 1024;
/** Images moyennées avant de considérer l'image stable et d'arrêter le calcul. */
const MAXN = 48;
/** Images moyennées avant de remplacer celle à l'écran, après un changement isolé (une lumière
 * cachée, un niveau tapé) : les toutes premières sautent, surtout près d'un rideau. */
const HOLD = 6;
/** … mais jamais plus longtemps que ça : une machine lente montre ce qu'elle a. */
const HOLD_MS = 200;
/** Deux changements plus rapprochés que ça (ms) : un geste en cours, l'image suit sans attendre. */
const GESTURE_MS = 250;
const FL = (f: Vec3): Vec3 => f.map((v) => v * v);

const eyeOf = (v: Camera): Vec3 => {
	const a = (v.az * Math.PI) / 180,
		e = (v.el * Math.PI) / 180;
	return [
		Math.sin(a) * Math.cos(e) * v.d,
		Math.max(-0.6, v.ty + Math.sin(e) * v.d),
		Math.cos(a) * Math.cos(e) * v.d - 2
	];
};
export const camM = (v: Camera, j = [0, 0]): { e: Vec3; vp: Mat } => {
	const e = eyeOf(v),
		p = persp((29 * Math.PI) / 180, 16 / 9, 0.2, 60);
	p[8] = j[0];
	p[9] = j[1];
	return { e, vp: mul(p, look(e, basis(e, [0, v.ty, -2]))) };
};

export class Renderer {
	readonly gl: WebGL2RenderingContext;
	/** Le projet affiché ; appeler `load` après l'avoir remplacé. */
	P!: Project;
	/** Index du tableau affiché. */
	cur = 0;
	/** Caméra de la vue en cours (l'export suit toujours `P.cam`). */
	V!: Camera;
	/** Projecteur isolé, ou null. */
	solo: number | null = null;
	/** Largeur affichée, en pixels CSS ; la définition suit `scale`. */
	private cssW = 0;
	private S: Record<string, Prog> = {};
	private scene: Scene;
	private shadow!: WebGLTexture;
	private sf!: WebGLFramebuffer;
	private A!: WebGLTexture;
	private N!: WebGLTexture;
	private Z!: WebGLTexture;
	private H!: WebGLTexture;
	private gf!: WebGLFramebuffer;
	private hf!: WebGLFramebuffer;
	private hz!: WebGLFramebuffer;
	private ac: Target[] = [];
	private bl: Target[] = [];
	private RW = 0;
	private RH = 0;
	private frame = 0;
	private dirty = true;
	private busy = false;
	/** Réduction de définition quand l'image ralentit : la résolution baisse avant la fluidité. */
	scale = 1;
	private slow = 0;
	private lt = 0;
	private raf = 0;
	/** Images à calculer avant d'afficher, date du dernier changement, canvas vidé par `size`. */
	private hold = 0;
	private changed = 0;
	private blank = true;
	/** Modèles importés, par empreinte : en route, ou déjà sur la carte. */
	private models = new Map<string, Promise<void>>();

	constructor(private cv: HTMLCanvasElement) {
		const gl = cv.getContext('webgl2', {
			antialias: false,
			alpha: false,
			powerPreference: 'high-performance',
			preserveDrawingBuffer: true
		});
		if (
			!gl ||
			!(gl.getExtension('EXT_color_buffer_float') || gl.getExtension('EXT_color_buffer_half_float'))
		)
			throw new Error('Ce navigateur ne peut pas afficher la 3D.');
		this.gl = gl;
		for (const k in SH) this.S[k] = prog(gl, SH[k]);
		this.shadow = tex(this.gl, SM, SM, gl.DEPTH_COMPONENT24, true, true);
		this.sf = fbo(this.gl, [], this.shadow);
		gl.disable(gl.CULL_FACE);
		this.scene = new Scene(gl);
	}

	/** Charge un projet (remplace le précédent) et reconstruit le plateau. */
	load(p: Project, cue = 0): void {
		this.P = p;
		this.cur = cl(cue, 0, p.cues.length - 1);
		this.V = { ...p.cam };
		this.scene.build(p);
		this.dirty = true;
	}

	/** Affiche le tableau `i` tout de suite, sans fondu : en conception on compare des états, on
	 * ne joue pas la conduite (en direct, les fondus viendront de padloom2). */
	go(i: number): void {
		if (i === this.cur) return;
		this.cur = i;
		this.dirty = true;
	}

	/** Reconstruit le plateau et les guirlandes du projet courant (dimensions, fond, accroche
	 * d'une guirlande changés), sans toucher à la vue ni au tableau affiché. */
	rebuild(): void {
		this.scene.build(this.P);
		this.dirty = true;
	}

	/** À appeler quand le document a changé sans changer de forme (niveaux, couleurs, visée). */
	touch(): void {
		this.dirty = true;
	}

	/** Charge les modèles importés que `P` cite et qu'on n'a pas encore ; `get` rend le fichier
	 * d'une empreinte. Ils apparaissent à l'image en arrivant ; rejette si l'un manque. */
	async need(P: Project, get: (m: string) => Promise<ArrayBuffer>): Promise<void> {
		for (const { m } of P.it)
			if (m && !this.models.has(m))
				this.models.set(
					m,
					get(m).then((b) => {
						this.scene.model(m, parseGlb(b));
						this.dirty = true;
					})
				);
		await Promise.all(this.models.values());
	}

	/** Où toucher un élément en Vue 3D, au-dessus de sa place (`Scene.mid`). */
	mid(i: Item): number {
		return this.scene.mid(i);
	}

	/** Ajuste la définition à la largeur affichée (pixels CSS). */
	fit(cssWidth: number): void {
		this.cssW = cssWidth;
		const w =
			Math.round((Math.min(1440, cssWidth * Math.min(2, devicePixelRatio || 1)) * this.scale) / 2) *
			2;
		if (w > 8) this.size(w, Math.round((w * 9) / 16));
	}

	start(): void {
		const loop = (t: number): void => {
			this.raf = requestAnimationFrame(loop);
			this.tick(t);
		};
		this.raf = requestAnimationFrame(loop);
	}

	stop(): void {
		cancelAnimationFrame(this.raf);
	}

	/** Libère le contexte WebGL. */
	destroy(): void {
		this.stop();
		this.gl.getExtension('WEBGL_lose_context')?.loseContext();
	}

	/** Image d'un tableau vu de `cam` (par défaut le cadrage enregistré), `N` images moyennées,
	 * largeur `W`. */
	async shot(
		c: Cue,
		W = 1920,
		N = 64,
		onp?: (p: number) => void,
		cam: Camera = this.P.cam
	): Promise<string> {
		await Promise.allSettled(this.models.values()); // une image exportée a tous ses objets
		this.busy = true;
		const o: [number, number] = [this.RW, this.RH];
		this.size(W, Math.round((W * 9) / 16));
		const s = resolve(this.P, c); // sans le solo : une image exportée montre tout
		let ex = 1;
		try {
			for (let i = 0; i < N; i++) {
				ex = this.sample(cam, s, c, i, 1 / (i + 1));
				if (i % 2) {
					onp?.(i / N);
					this.gl.flush();
					await new Promise((r) => setTimeout(r));
				}
			}
			this.post(ex);
			return this.cv.toDataURL('image/png');
		} finally {
			this.size(...o);
			this.busy = false;
			this.dirty = true;
		}
	}

	private C(): Cue {
		return this.P.cues[this.cur];
	}

	private tick(t: number): void {
		// Pas de tampons avant le premier `fit()` : le projet peut arriver avant le ResizeObserver.
		if (!this.P || !this.RW || this.busy || document.hidden) return;
		if (this.dirty) {
			this.frame = 0;
			this.dirty = false;
			this.hold = t - this.changed > GESTURE_MS ? HOLD : 0;
			this.changed = t;
		}
		if (this.frame >= MAXN) return;
		const dt = t - this.lt;
		this.lt = t;
		if (this.frame > 2 && dt < 900) {
			this.slow = this.slow * 0.9 + dt * 0.1;
			if (this.slow > 75 && this.scale > 0.45) {
				this.scale *= 0.8;
				this.slow = 40;
				this.fit(this.cssW);
			}
		}
		const c = this.C(),
			s = resolve(this.P, c, this.solo),
			ex = this.sample(this.V, s, c, this.frame, 1 / (this.frame + 1));
		if (this.blank || this.frame >= this.hold || t - this.changed > HOLD_MS) this.post(ex);
		this.frame++;
	}

	// ---------- WebGL ----------

	private size(w: number, h: number): void {
		if (w === this.RW && h === this.RH) return;
		const gl = this.gl;
		if (this.RW) {
			for (const t of [this.A, this.N, this.Z, this.H]) gl.deleteTexture(t);
			for (const f of [this.gf, this.hf, this.hz]) gl.deleteFramebuffer(f);
			for (const q of [...this.ac, ...this.bl]) {
				gl.deleteTexture(q.t);
				gl.deleteFramebuffer(q.f);
			}
		}
		this.RW = this.cv.width = w;
		this.RH = this.cv.height = h;
		this.blank = true; // redimensionner un canvas l'efface
		const hf = gl.RGBA16F;
		this.A = tex(this.gl, w, h, gl.RGBA8, false);
		this.N = tex(this.gl, w, h, gl.RGB10_A2, false);
		this.Z = tex(this.gl, w, h, gl.DEPTH_COMPONENT24, false);
		this.H = tex(this.gl, w, h, hf);
		this.gf = fbo(this.gl, [this.A, this.N], this.Z);
		this.hf = fbo(this.gl, [this.H]);
		this.hz = fbo(this.gl, [this.H], this.Z);
		this.ac = [0, 1].map(() => {
			const t = tex(this.gl, w, h, hf);
			return { t, f: fbo(this.gl, [t]), w, h };
		});
		this.bl = [2, 4, 8, 16, 32].map((k) => {
			const W = Math.max(1, (w / k) | 0),
				Hh = Math.max(1, (h / k) | 0),
				t = tex(this.gl, W, Hh, hf);
			return { t, f: fbo(this.gl, [t]), w: W, h: Hh };
		});
		this.frame = 0;
	}

	private use(n: string): Uniforms {
		this.gl.useProgram(this.S[n].p);
		return this.S[n].u;
	}
	private bind(i: number, t: WebGLTexture): void {
		this.gl.activeTexture(this.gl.TEXTURE0 + i);
		this.gl.bindTexture(this.gl.TEXTURE_2D, t);
	}
	private tri(): void {
		this.gl.bindVertexArray(this.scene.empty);
		this.gl.drawArrays(this.gl.TRIANGLES, 0, 3);
	}

	private draw(U: Uniforms, list: Obj[]): void {
		const gl = this.gl;
		for (const o of list) {
			gl.uniformMatrix4fv(U.M, false, o.M);
			if (U.col) {
				const c: number[] = [];
				for (let i = 0; i < 4; i++) c.push(...(o.c[i] || o.c[0]));
				gl.uniform3fv(U.col, c);
				gl.uniform1f(U.rough, o.r);
				gl.uniform1i(U.mat, o.t);
			}
			gl.bindVertexArray(o.m.a);
			gl.drawElements(gl.TRIANGLES, o.m.n, gl.UNSIGNED_INT, 0);
		}
	}

	/** Une image de la scène, ajoutée à la moyenne avec le poids `alpha`. Renvoie l'exposition. */
	private sample(v: Camera, s: Levels, c: Cue, n: number, alpha: number): number {
		const gl = this.gl,
			P = this.P,
			G = this.scene.G,
			RW = this.RW,
			RH = this.RH;
		const j = [((hal(n + 1, 2) - 0.5) * 2) / RW, ((hal(n + 1, 3) - 0.5) * 2) / RH],
			cm = camM(v, j),
			iv = inv(cm.vp),
			all = this.scene.objs(P, c, true),
			cast = this.scene.objs(P, c, false);
		let U: Uniforms;
		gl.disable(gl.BLEND);
		gl.enable(gl.DEPTH_TEST);
		gl.depthMask(true);
		gl.depthFunc(gl.LESS);
		gl.bindFramebuffer(gl.FRAMEBUFFER, this.gf);
		gl.viewport(0, 0, RW, RH);
		gl.clearColor(0, 0, 0, 0);
		gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
		U = this.use('geo');
		gl.uniformMatrix4fv(U.VP, false, cm.vp);
		this.draw(U, all);
		// sources visibles
		gl.bindFramebuffer(gl.FRAMEBUFFER, this.hz);
		gl.clearColor(0, 0, 0, 1);
		gl.clear(gl.COLOR_BUFFER_BIT);
		gl.depthMask(false);
		U = this.use('emi');
		gl.uniformMatrix4fv(U.VP, false, cm.vp);
		const ex = 2 ** s.ev / 115,
			cap = (v: Vec3): Vec3 => {
				const m = Math.max(...v, 1e-6),
					k = Math.min(1, 9 / ex / m);
				return v.map((x) => x * k);
			};
		const gp: number[] = [],
			gc: number[] = [];
		for (const g of P.gu)
			bulbPos(g).forEach((p, i) => {
				const r = FL(s.g[g.id]?.[i] || [0, 0, 0]),
					h = lin(g.c[i] || BC[0]);
				gl.uniform3fv(U.e, cap(r.map((x, q) => x * 70 + h[q] * 0.5)));
				gl.uniformMatrix4fv(U.M, false, place(p[0], p[1], p[2], 0));
				gl.bindVertexArray(G.bulb.a);
				gl.drawElements(gl.TRIANGLES, G.bulb.n, gl.UNSIGNED_INT, 0);
				if (gp.length < 256 && Math.max(...r) > 0.004) {
					gp.push(...p, 1);
					gc.push(...r, 1);
				}
			});
		for (const f of P.fx) {
			const r = FL(s.f[f.id] || [0, 0, 0]);
			if (Math.max(...r) < 1) continue;
			const e = [f.x, f.y, f.z],
				d = nrm(sub([f.tx, f.ty, f.tz], e)),
				w = nrm(sub(cm.e, e)),
				a = Math.max(0, dot(d, w)),
				q = mad(e, d, 0.02);
			gl.uniform3fv(U.e, cap(r.map((x) => x * (0.02 + a ** 12))));
			gl.uniformMatrix4fv(U.M, false, place(q[0], q[1], q[2], 0));
			gl.bindVertexArray(G.lens.a);
			gl.drawElements(gl.TRIANGLES, G.lens.n, gl.UNSIGNED_INT, 0);
		}
		gl.disable(gl.DEPTH_TEST);
		const gb = (U: Uniforms): void => {
			this.bind(0, this.A);
			this.bind(1, this.N);
			this.bind(2, this.Z);
			gl.uniform1i(U.A, 0);
			gl.uniform1i(U.N, 1);
			gl.uniform1i(U.Z, 2);
			gl.uniformMatrix4fv(U.iVP, false, iv);
			gl.uniform3fv(U.eye, cm.e);
		};
		const bp: number[] = [],
			bc: number[] = [],
			bn: number[] = [],
			fA = lin(FLOOR[P.sol][0]).map((x) => x * 0.8),
			kA = lin(BACK[P.fond]);
		let tot = [0, 0, 0];
		P.fx.forEach((f, ix) => {
			const I = FL(s.f[f.id] || [0, 0, 0]);
			if (Math.max(...I) < 0.5) return;
			const t = T[f.t],
				e = [f.x, f.y, f.z],
				tg = [f.tx, f.ty, f.tz],
				[x, y, z] = basis(e, tg),
				tn = Math.tan((f.a * Math.PI) / 360),
				a = hal(n + 1 + ix * 7, 2) * 6.283,
				r = Math.sqrt(hal(n + 1 + ix * 7, 3)) * (f.t == 'dec' ? 0.035 : 0.065),
				q = mad(mad(e, x, Math.cos(a) * r), y, Math.sin(a) * r);
			const LM = mul(
				persp(Math.min(2.7, 2 * Math.atan(tn * t.x * 1.06)), 1, 0.12, 24),
				look(q, [x, y, z])
			);
			gl.disable(gl.BLEND);
			gl.enable(gl.DEPTH_TEST);
			gl.depthMask(true);
			gl.bindFramebuffer(gl.FRAMEBUFFER, this.sf);
			gl.viewport(0, 0, SM, SM);
			gl.clear(gl.DEPTH_BUFFER_BIT);
			gl.enable(gl.POLYGON_OFFSET_FILL);
			gl.polygonOffset(1.5, 2);
			U = this.use('dep');
			gl.uniformMatrix4fv(U.VP, false, LM);
			this.draw(U, cast);
			gl.disable(gl.POLYGON_OFFSET_FILL);
			gl.disable(gl.DEPTH_TEST);
			gl.enable(gl.BLEND);
			gl.blendFunc(gl.ONE, gl.ONE);
			gl.bindFramebuffer(gl.FRAMEBUFFER, this.hf);
			gl.viewport(0, 0, RW, RH);
			U = this.use('spot');
			gb(U);
			this.bind(3, this.shadow);
			gl.uniform1i(U.S, 3);
			gl.uniformMatrix4fv(U.LM, false, LM);
			gl.uniform3fv(U.lp, e);
			gl.uniform3fv(U.lq, q);
			gl.uniform3fv(U.ax, x);
			gl.uniform3fv(U.ay, y);
			gl.uniform3fv(U.az, z);
			gl.uniform3fv(U.I, I);
			gl.uniform1f(U.tn, tn);
			gl.uniform1f(U.ext, t.x);
			gl.uniform1f(
				U.net,
				f.t == 'dec' ? 0.02 + ((100 - f.net) / 100) * 0.7 : 0.35 + ((100 - f.net) / 100) * 0.6
			);
			gl.uniform1f(U.haze, (P.haze / 100) * 0.5);
			gl.uniform1f(U.seed, hal(n + 1, 2));
			gl.uniform4fv(
				U.cut,
				f.c.map((v) => v / 100)
			);
			const ro = (f.rot * Math.PI) / 180;
			gl.uniform2f(U.rot, Math.cos(ro), Math.sin(ro));
			gl.uniform1i(U.kind, t.k);
			this.tri();
			// rebond : là où l'axe touche le sol ou le fond
			const d = z.map((v) => -v);
			let h = 30,
				N = [0, 1, 0],
				al = fA;
			if (d[1] < 0) h = -e[1] / d[1];
			if (d[2] < 0 && (-P.D - e[2]) / d[2] < h) {
				h = (-P.D - e[2]) / d[2];
				N = [0, 0, 1];
				al = kA;
			}
			const O = mad(mad(e, d, h), N, 0.15),
				fl = Math.PI * tn * tn * 0.6;
			if (h < 20 && bp.length < 80) {
				bp.push(...O, 1);
				bn.push(...N, 0);
				bc.push(...I.map((v, i) => (v * fl * al[i]) / Math.PI), 1);
			}
			tot = tot.map((v, i) => v + I[i] * fl * al[i]);
		});
		gl.enable(gl.BLEND);
		gl.blendFunc(gl.ONE, gl.ONE);
		gl.bindFramebuffer(gl.FRAMEBUFFER, this.hf);
		gl.viewport(0, 0, RW, RH);
		U = this.use('amb');
		gb(U);
		const oc: number[] = [];
		for (const i of P.it) {
			const p = c.pl[i.id];
			if (i.t == 'perso' && p?.on && oc.length < 32)
				oc.push(p.x, p.p == 'assis' ? 1.3 : p.p == 'prostre' ? 0.95 : 1.75, p.z, 0);
		}
		const ar = (l: WebGLUniformLocation | null, a: number[], n: number): void => {
			if (l)
				gl.uniform4fv(
					l,
					new Float32Array(n * 4).map((_, i) => a[i] || 0)
				);
		};
		ar(U.Bp, bp, 20);
		ar(U.Bc, bc, 20);
		ar(U.Bn, bn, 20);
		ar(U.Gp, gp, 64);
		ar(U.Gc, gc, 64);
		ar(U.Oc, oc, 8);
		gl.uniform1i(U.nb, bp.length / 4);
		gl.uniform1i(U.ng, gp.length / 4);
		gl.uniform1i(U.no, oc.length / 4);
		gl.uniform3fv(
			U.base,
			tot.map((v) => v / 900 + 0.02)
		);
		this.tri();
		gl.disable(gl.BLEND);
		const A = this.ac;
		gl.bindFramebuffer(gl.FRAMEBUFFER, A[1].f);
		U = this.use('acc');
		this.bind(0, A[0].t);
		this.bind(1, this.H);
		gl.uniform1i(U.A, 0);
		gl.uniform1i(U.B, 1);
		gl.uniform1f(U.k, alpha);
		this.tri();
		A.reverse();
		return ex;
	}

	/** Halo, exposition, conversion des couleurs, vers le canvas. */
	private post(ex: number): void {
		const gl = this.gl,
			A = this.ac[0],
			B = this.bl;
		this.blank = false;
		let U = this.use('dn'),
			src = A.t,
			w = this.RW,
			h = this.RH;
		B.forEach((b, i) => {
			gl.bindFramebuffer(gl.FRAMEBUFFER, b.f);
			gl.viewport(0, 0, b.w, b.h);
			this.bind(0, src);
			gl.uniform1i(U.A, 0);
			gl.uniform2f(U.px, 0.5 / w, 0.5 / h);
			gl.uniform1f(U.cp, i ? 3e4 : 9 / ex);
			this.tri();
			src = b.t;
			w = b.w;
			h = b.h;
		});
		U = this.use('up');
		gl.enable(gl.BLEND);
		gl.blendFunc(gl.ONE, gl.ONE);
		for (let i = B.length - 1; i > 0; i--) {
			gl.bindFramebuffer(gl.FRAMEBUFFER, B[i - 1].f);
			gl.viewport(0, 0, B[i - 1].w, B[i - 1].h);
			this.bind(0, B[i].t);
			gl.uniform1i(U.A, 0);
			gl.uniform2f(U.px, 1 / B[i].w, 1 / B[i].h);
			this.tri();
		}
		gl.disable(gl.BLEND);
		gl.bindFramebuffer(gl.FRAMEBUFFER, null);
		gl.viewport(0, 0, this.RW, this.RH);
		U = this.use('out');
		this.bind(0, A.t);
		this.bind(1, B[0].t);
		gl.uniform1i(U.A, 0);
		gl.uniform1i(U.B, 1);
		gl.uniform1f(U.ex, ex);
		this.tri();
	}
}
