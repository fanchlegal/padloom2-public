<script lang="ts">
	// La mire : le bord exact de l'image, à amener sur le bord de l'écran de la salle, des carreaux et
	// un cercle qui disent si elle est restée d'équerre. Posée dans l'image, elle se déforme avec elle.
	let { width, height }: { width: number; height: number } = $props();

	const step = $derived(height / 10);
	/** Des positions à partir du milieu, dans les deux sens. */
	const lines = (size: number) => {
		const count = Math.floor(size / 2 / step);
		return Array.from({ length: 2 * count + 1 }, (_, i) => size / 2 + (i - count) * step);
	};
	const thin = $derived(Math.max(1, height / 700));
</script>

<svg viewBox="0 0 {width} {height}" aria-hidden="true">
	<rect {width} {height} />
	<g stroke="#777" stroke-width={thin}>
		{#each lines(width) as x (x)}<line x1={x} x2={x} y1="0" y2={height} />{/each}
		{#each lines(height) as y (y)}<line x1="0" x2={width} y1={y} y2={y} />{/each}
	</g>
	<g stroke="#fff" stroke-width={thin * 2} fill="none">
		<line x1="0" y1="0" x2={width} y2={height} />
		<line x1={width} y1="0" x2="0" y2={height} />
		<circle cx={width / 2} cy={height / 2} r={Math.min(width, height) * 0.4} />
		<!-- Moitié du trait hors de l'image : le bord blanc est le bord. -->
		<rect {width} {height} stroke-width={thin * 8} />
	</g>
</svg>

<style>
	svg {
		position: absolute;
		inset: 0;
		width: 100%;
		height: 100%;
	}
	g rect {
		fill: none;
	}
</style>
