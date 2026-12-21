<script lang="ts">
	// Un réglage de l'inspecteur : le nom et la valeur sur une ligne, le curseur dessous.
	let {
		label,
		value = $bindable(),
		min,
		max,
		step = 1,
		unit = ''
	}: {
		label: string;
		value: number;
		min: number;
		max: number;
		step?: number;
		unit?: string;
	} = $props();
	const id = $props.id();
	const fmt = (v: number) => String(Math.round(v * 100) / 100).replace('.', ',') + unit;
</script>

<label class="s" for={id}>
	<span>{label}</span>
	<output>{fmt(value)}</output>
	<input type="range" {id} {min} {max} {step} bind:value />
</label>

<style>
	.s {
		display: grid;
		grid-template-columns: minmax(0, 1fr) auto;
		align-items: center;
		gap: 2px 8px;
		margin-bottom: 10px;
		font-size: 12px;
		color: var(--text-secondary);
	}
	output {
		font-family: var(--font-mono);
		font-size: 12px;
		color: var(--text-secondary);
	}
	input {
		grid-column: 1 / -1;
	}
</style>
