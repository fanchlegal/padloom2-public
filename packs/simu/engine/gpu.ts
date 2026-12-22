// Outils WebGL2 : programmes, maillages envoyés à la carte, textures, cibles de rendu.

/** Un maillage à envoyer : fabriqué ici (`Mesh`) ou lu dans un fichier (`glb.ts`). */
export type Shape = Record<'p' | 'n' | 'w' | 'i', ArrayLike<number>>;
export type Uniforms = Record<string, WebGLUniformLocation | null>;
export interface Prog {
	p: WebGLProgram;
	u: Uniforms;
}
export interface GpuMesh {
	a: WebGLVertexArrayObject;
	n: number;
	free(): void;
}

/** Compile un programme et indexe ses uniformes par nom (sans `[0]`). */
export function prog(gl: WebGL2RenderingContext, [v, f]: [string, string]): Prog {
	const p = gl.createProgram();
	for (const [t, s] of [
		[gl.VERTEX_SHADER, v],
		[gl.FRAGMENT_SHADER, f]
	] as [number, string][]) {
		const h = gl.createShader(t)!;
		gl.shaderSource(h, s);
		gl.compileShader(h);
		if (!gl.getShaderParameter(h, gl.COMPILE_STATUS))
			throw Error(gl.getShaderInfoLog(h) ?? 'shader');
		gl.attachShader(p, h);
	}
	gl.linkProgram(p);
	if (!gl.getProgramParameter(p, gl.LINK_STATUS))
		throw Error(gl.getProgramInfoLog(p) ?? 'programme');
	const u: Uniforms = {};
	for (let i = 0; i < gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS); i++) {
		const a = gl.getActiveUniform(p, i)!;
		u[a.name.replace('[0]', '')] = gl.getUniformLocation(p, a.name);
	}
	return { p, u };
}

/** Envoie un maillage à la carte : positions (0), normales (1), poids de matière (2). */
export function upload(gl: WebGL2RenderingContext, m: Shape): GpuMesh {
	const a = gl.createVertexArray(),
		bf: WebGLBuffer[] = [];
	gl.bindVertexArray(a);
	[m.p, m.n, m.w].forEach((d, i) => {
		const b = gl.createBuffer();
		bf.push(b);
		gl.bindBuffer(gl.ARRAY_BUFFER, b);
		gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(d), gl.STATIC_DRAW);
		gl.enableVertexAttribArray(i);
		gl.vertexAttribPointer(i, i == 2 ? 4 : 3, gl.FLOAT, false, 0, 0);
	});
	const b = gl.createBuffer();
	bf.push(b);
	gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, b);
	gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint32Array(m.i), gl.STATIC_DRAW);
	gl.bindVertexArray(null);
	return {
		a,
		n: m.i.length,
		free() {
			bf.forEach((x) => gl.deleteBuffer(x));
			gl.deleteVertexArray(a);
		}
	};
}

export function tex(
	gl: WebGL2RenderingContext,
	w: number,
	h: number,
	f: number,
	lin = true,
	cmp = false
): WebGLTexture {
	const t = gl.createTexture();
	gl.bindTexture(gl.TEXTURE_2D, t);
	gl.texStorage2D(gl.TEXTURE_2D, 1, f, w, h);
	const m = lin ? gl.LINEAR : gl.NEAREST;
	for (const [k, v] of [
		[gl.TEXTURE_MIN_FILTER, m],
		[gl.TEXTURE_MAG_FILTER, m],
		[gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE],
		[gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]
	])
		gl.texParameteri(gl.TEXTURE_2D, k, v);
	if (cmp) gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_COMPARE_MODE, gl.COMPARE_REF_TO_TEXTURE);
	return t;
}

export function fbo(
	gl: WebGL2RenderingContext,
	c: WebGLTexture[],
	d?: WebGLTexture
): WebGLFramebuffer {
	const f = gl.createFramebuffer();
	gl.bindFramebuffer(gl.FRAMEBUFFER, f);
	c.forEach((t, i) =>
		gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0 + i, gl.TEXTURE_2D, t, 0)
	);
	if (d) gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, d, 0);
	gl.drawBuffers(c.length ? c.map((_, i) => gl.COLOR_ATTACHMENT0 + i) : [gl.NONE]);
	return f;
}
