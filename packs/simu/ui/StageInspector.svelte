<script lang="ts">
	// L'inspecteur du plateau : dimensions, sol, fond, brouillard. Ouvert par Salle → Plateau….
	import type { Editor } from './editor.svelte';
	import Slider from './Slider.svelte';

	let { ed }: { ed: Editor } = $props();
</script>

<h4>Plateau</h4>
<div class="sub">{ed.P.salle || 'Sans salle'}</div>
<Slider label="Ouverture" bind:value={ed.P.W} min={4} max={14} step={0.5} unit=" m" />
<Slider label="Profondeur" bind:value={ed.P.D} min={3} max={10} step={0.5} unit=" m" />
<Slider label="Hauteur" bind:value={ed.P.H} min={2.5} max={7} step={0.1} unit=" m" />
<div class="two">
	<label class="f"
		><span class="lb">Sol</span>
		<select bind:value={ed.P.sol}>
			<option value="bois">Parquet</option>
			<option value="noir">Tapis noir</option>
			<option value="gris">Sol gris</option>
		</select></label
	>
	<label class="f"
		><span class="lb">Fond</span>
		<select bind:value={ed.P.fond}>
			<option value="velours">Velours noir</option>
			<option value="toile">Toile grise</option>
			<option value="cyclo">Cyclo blanc</option>
		</select></label
	>
</div>
<Slider label="Brouillard" bind:value={ed.P.haze} min={0} max={100} unit=" %" />
