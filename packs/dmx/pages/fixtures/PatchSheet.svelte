<script lang="ts">
	import { flushSync } from 'svelte';
	import type { Fixture, PatchAlert } from '../../types';
	import { patchRows, roleList, span } from './patch-sheet';

	// Le patch sur papier, pour accrocher et adresser. Invisible à l'écran ; à l'impression, il
	// remplace la page.
	let {
		project,
		fixtures,
		alerts,
		deviceName
	}: {
		project: string;
		fixtures: Fixture[];
		alerts: PatchAlert[];
		deviceName: (id: number) => string;
	} = $props();

	const rows = $derived(patchRows(fixtures, alerts, deviceName));
	const today = () => new Date().toLocaleDateString('fr-FR', { dateStyle: 'long' });
	let date = $state(today());
</script>

<svelte:window onbeforeprint={() => flushSync(() => (date = today()))} />

<!-- Sortie de l'application et posée dans `body` : là-bas, tout tient dans la hauteur de l'écran et
     une longue liste serait coupée. Le titre est dans l'en-tête du tableau, répété à chaque page. -->
<table
	class="feuille-patch"
	{@attach (node) => {
		document.body.append(node);
		return () => node.remove();
	}}
>
	<colgroup>
		<col style:width="15%" />
		<col style:width="10%" />
		<col style:width="22%" />
		<col style:width="12%" />
		<col style:width="11%" />
		<col style:width="30%" />
	</colgroup>
	<thead>
		<tr class="head">
			<th colspan="6">
				<span class="title">Projecteurs</span>
				<span class="place">{project} · {date}</span>
			</th>
		</tr>
		<tr>
			<th>Périphérique</th>
			<th class="address">Adresse</th>
			<th>Projecteur</th>
			<th>Catégorie</th>
			<th class="channels">Canaux</th>
			<th>Rôles</th>
		</tr>
	</thead>
	<tbody>
		{#each rows as r, i (r.fixture.id)}
			<tr
				class:noted={r.alerts.length > 0}
				class:next-device={i > 0 && r.fixture.device_id !== rows[i - 1].fixture.device_id}
			>
				<td>{r.device}</td>
				<td class="address">{r.first}</td>
				<td class="name">{r.fixture.name}</td>
				<td>{r.fixture.category ?? '—'}</td>
				<td class="channels">{r.roles.length > 0 ? span(r.first, r.last) : '—'}</td>
				<td>{roleList(r.roles)}</td>
			</tr>
			{#each r.alerts as a, n (n)}
				<tr class="note">
					<td colspan="2"></td>
					<td colspan="4"><span class:wrong={a.a_corriger}>{a.texte}</span></td>
				</tr>
			{/each}
		{/each}
	</tbody>
</table>

<style>
	.feuille-patch {
		display: none;
	}
	@media print {
		:global(:root:has(> body > .feuille-patch)),
		:global(body:has(> .feuille-patch)) {
			height: auto;
			background: #fff;
			color-scheme: light;
		}
		:global(body:has(> .feuille-patch) > :not(.feuille-patch)) {
			display: none !important;
		}
		.feuille-patch {
			display: table;
			table-layout: fixed;
			width: 100%;
			border-collapse: collapse;
			background: #fff;
			color: #000;
			font-size: 10pt;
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
			padding: 4pt 5pt;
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
		.next-device td {
			border-top: 1.5pt solid #000;
		}
		.address,
		.channels {
			white-space: nowrap;
			font-variant-numeric: tabular-nums;
		}
		td.address {
			font-size: 13pt;
			font-weight: 700;
			line-height: 1;
		}
		.name {
			font-weight: 700;
		}
		/* Collée à son projecteur : le trait passe dessous, le saut de page aussi. */
		.noted td,
		.note:has(+ .note) td {
			border-bottom: 0;
		}
		.note {
			break-before: avoid;
		}
		.note td {
			padding-top: 0;
			font-size: 9pt;
		}
		.wrong {
			display: block;
			padding: 2pt 4pt;
			border: 1pt solid #000;
			font-weight: 700;
		}
	}
</style>
