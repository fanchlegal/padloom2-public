<script lang="ts">
	// Trois cotes en mètres côte à côte (jardin / cour, hauteur, lointain / salle) sous un titre.
	let {
		label,
		o,
		keys,
		names = ['Côté', 'Haut.', 'Prof.'],
		step = 0.05
	}: {
		label: string;
		o: object;
		keys: [string, string, string];
		names?: [string, string, string];
		step?: number;
	} = $props();
	const r = $derived(o as Record<string, number>);
	const round = (v: number) => Math.round(v * 100) / 100;
</script>

<div class="f">
	<span class="lb">{label}</span>
	<div class="three">
		{#each keys as k, i (k)}
			<label
				><input
					type="number"
					{step}
					aria-label="{label} : {names[i]}"
					bind:value={() => round(r[k]), (v) => (r[k] = Number(v) || 0)}
				/><small>{names[i]}</small></label
			>
		{/each}
	</div>
</div>

<style>
	.three {
		display: grid;
		grid-template-columns: repeat(3, minmax(0, 1fr));
		gap: 6px;
	}
	small {
		display: block;
		margin-top: 2px;
		font-size: 10.5px;
		color: var(--text-hint);
	}
</style>
