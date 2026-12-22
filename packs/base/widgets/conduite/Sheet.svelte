<script lang="ts">
	import { flushSync } from 'svelte';
	import type { Widget } from '$lib/types';
	import { titleOf, type Passage } from './state';

	// La conduite sur papier. Invisible à l'écran ; à l'impression, elle remplace la page.
	let {
		title,
		place,
		passages,
		pads
	}: { title: string; place: string; passages: Passage[]; pads: Widget[] } = $props();

	const today = () => new Date().toLocaleDateString('fr-FR', { dateStyle: 'long' });
	let date = $state(today());

	function padName(no: number | null): string {
		if (no === null) return '—';
		const pad = pads.find((w) => w.local_no === no);
		return pad ? `${pad.style.label || 'Sans libellé'} (#${no})` : `Pad #${no} introuvable`;
	}
</script>

<svelte:window onbeforeprint={() => flushSync(() => (date = today()))} />

<!-- Sortie de l'application et posée dans `body` : là-bas, tout tient dans la hauteur de l'écran et
     une longue liste serait coupée. Le titre est dans l'en-tête du tableau, répété à chaque page. -->
<table
	class="feuille-conduite"
	{@attach (node) => {
		document.body.append(node);
		return () => node.remove();
	}}
>
	<colgroup>
		<col style:width="6%" />
		<col style:width="35%" />
		<col style:width="20%" />
		<col style:width="39%" />
	</colgroup>
	<thead>
		<tr class="head">
			<th colspan="4">
				<span class="title">{title}</span>
				<span class="place">{place} · {date}</span>
			</th>
		</tr>
		<tr>
			<th class="no">N°</th>
			<th>Passage</th>
			<th>Pad</th>
			<th>Quand lancer la suite</th>
		</tr>
	</thead>
	<tbody>
		{#each passages as p, i (p.id)}
			<tr>
				<td class="no">{i + 1}</td>
				<td class="passage">{titleOf(p, pads)}</td>
				<td>{padName(p.pad)}</td>
				<td>{p.note}</td>
			</tr>
		{/each}
	</tbody>
</table>

<style>
	.feuille-conduite {
		display: none;
	}
	@media print {
		:global(:root:has(> body > .feuille-conduite)),
		:global(body:has(> .feuille-conduite)) {
			height: auto;
			background: #fff;
			color-scheme: light;
		}
		:global(body:has(> .feuille-conduite) > :not(.feuille-conduite)) {
			display: none !important;
		}
		.feuille-conduite {
			display: table;
			table-layout: fixed;
			width: 100%;
			border-collapse: collapse;
			background: #fff;
			color: #000;
			font-size: 12pt;
			line-height: 1.35;
		}
		thead {
			display: table-header-group;
		}
		tr {
			break-inside: avoid;
		}
		th,
		td {
			padding: 5pt 6pt;
			text-align: left;
			vertical-align: top;
			overflow-wrap: anywhere;
			border-bottom: 0.5pt solid #000;
		}
		th {
			font-size: 9pt;
			border-bottom-width: 1.5pt;
		}
		.head th {
			padding: 0 0 8pt;
			border: 0;
			font-weight: 400;
		}
		.title {
			display: block;
			font-size: 16pt;
			font-weight: 700;
		}
		.place {
			font-size: 10pt;
		}
		.no {
			text-align: right;
			white-space: nowrap;
			font-variant-numeric: tabular-nums;
		}
		.passage {
			font-weight: 700;
		}
	}
</style>
