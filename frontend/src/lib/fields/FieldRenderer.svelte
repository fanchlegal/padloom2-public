<script lang="ts" module>
	// Valeur sentinelle de l'option « Nouveau… » d'un `ref` creatable — jamais stockée.
	const NEW = '__new__';
</script>

<script lang="ts">
	// Rendu d'UN champ déclaratif, partagé par le panneau de blocs (ConfigPanel) et
	// l'inspecteur de widget (WidgetInspector) — cf. tâche R1. Avant, chacun avait sa
	// propre cascade de branches, sans rapport l'une avec l'autre.
	//
	// Vocabulaire figé à huit types (CAHIER_DES_CHARGES.md §2, invariant 4) :
	// text · number · bool · select · color · json · python · ref
	//
	// Un type inconnu de cette liste peut être rendu par un pack (`packs/*/fields/<type>.svelte`,
	// cf. `registry.ts`) : c'est ainsi que le navigateur de fichiers audio est arrivé, sans que
	// le noyau ait à le connaître. Sans pack pour le rendre, on retombe sur un champ texte.

	import { tick } from 'svelte';
	import CodeEditor from '$lib/components/CodeEditor.svelte';
	import { entitiesOf, filterEntities, loadEntities } from '$lib/entities.svelte';
	import { fieldComponent } from './registry';
	import type { ConfigField } from '$lib/blocks/node-kinds';

	let {
		field,
		value,
		onChange
	}: {
		field: ConfigField;
		value: unknown;
		onChange: (value: unknown) => void;
	} = $props();

	// Un champ `ref` déclare le `kind` qu'il vise ; le chargement est mis en cache par
	// `entities.svelte.ts`, donc appeler ça à chaque rendu ne coûte rien après le premier.
	$effect(() => {
		if (field.type === 'ref' && field.entity) loadEntities(field.entity);
	});

	const rows = $derived(
		field.type === 'ref' && field.entity
			? filterEntities(entitiesOf(field.entity), field.filter)
			: []
	);

	// Les ids d'entité sont des nombres partout sauf pour les kinds « virtuels » dont
	// l'id EST le nom (audio_channel). On respecte le type de l'entité listée plutôt
	// que de forcer Number() : `Number('principal')` vaut NaN.
	function coerceId(raw: string): number | string | null {
		if (raw === '') return null;
		const match = rows.find((row) => String(row.id) === raw);
		if (match) return match.id;
		return /^\d+$/.test(raw) ? Number(raw) : raw;
	}

	// Brouillon de saisie JSON : le texte tapé peut être temporairement invalide (accolade
	// pas encore fermée) sans qu'on écrase la valeur déjà enregistrée.
	let jsonDraft = $state<string | null>(null);
	const jsonText = $derived(jsonDraft ?? JSON.stringify(value ?? field.default ?? [], null, 2));

	function onJsonInput(text: string) {
		jsonDraft = text;
		try {
			onChange(JSON.parse(text));
		} catch {
			// JSON invalide en cours de frappe : on garde le brouillon, pas de mise à jour.
		}
	}

	// Champ `json` avec `columns` : la valeur s'édite en grille (dans un `<dialog>`, le panneau
	// est trop étroit), le format stocké reste le même. Deux formes :
	// - liste de dictionnaires : une ligne par élément, une colonne par clé ;
	// - objet clé -> valeur (exactement deux colonnes : la clé, puis la valeur) : une ligne par entrée.
	type Column = NonNullable<ConfigField['columns']>[number];
	type Row = Record<string, unknown>;
	let tableDialog = $state<HTMLDialogElement | null>(null);
	let jsonDialog = $state<HTMLDialogElement | null>(null);
	const jsonInvalid = $derived(
		jsonDraft !== null &&
			(() => {
				try {
					JSON.parse(jsonDraft);
					return false;
				} catch {
					return true;
				}
			})()
	);
	const raw = $derived(value ?? field.default);
	const isMap = $derived(
		field.columns?.length === 2 && !!raw && typeof raw === 'object' && !Array.isArray(raw)
	);
	const tableRows = $derived.by((): Row[] | null => {
		if (!field.columns) return null;
		if (isMap) {
			const [k, v] = field.columns;
			return Object.entries(raw as Row).map(([key, val]) => ({ [k.key]: key, [v.key]: val }));
		}
		const ok =
			Array.isArray(raw) && raw.every((r) => r && typeof r === 'object' && !Array.isArray(r));
		return ok ? (raw as Row[]) : null;
	});

	function emit(rows: Row[]) {
		if (!isMap) return onChange(rows);
		const [k, v] = field.columns!;
		const keys = rows.map((r) => String(r[k.key]));
		// Deux lignes de même clé se fondraient en une : on refuse la saisie plutôt que perdre une ligne.
		if (new Set(keys).size < keys.length) return;
		onChange(Object.fromEntries(rows.map((r) => [String(r[k.key]), r[v.key]])));
	}
	function blankCell(c: Column): unknown {
		return c.type === 'number' ? 0 : c.type === 'select' ? (c.options?.[0] ?? '') : '';
	}
	function setCell(i: number, col: Column, text: string) {
		const next = (tableRows ?? []).map((r) => ({ ...r }));
		next[i][col.key] = col.type === 'number' ? (text === '' ? '' : Number(text)) : text;
		emit(next);
	}
	function addRow() {
		const blank: Row = Object.fromEntries((field.columns ?? []).map((c) => [c.key, blankCell(c)]));
		if (isMap) {
			const taken = new Set((tableRows ?? []).map((r) => String(r[field.columns![0].key])));
			let n = 1;
			while (taken.has(`cle${n}`)) n++;
			blank[field.columns![0].key] = `cle${n}`;
		}
		emit([...(tableRows ?? []), blank]);
	}
	function removeRow(i: number) {
		emit((tableRows ?? []).filter((_, j) => j !== i));
	}

	// Éditeur Python : le panneau ne fait que ~260px, imbitable pour du vrai code — un
	// `<dialog>` natif pour éditer confortablement (même raison que l'éditeur de checklist).
	let pythonDialog = $state<HTMLDialogElement | undefined>();

	const selected = $derived(Array.isArray(value) ? (value as (number | string)[]) : []);
	const isKnownRef = $derived(rows.some((row) => row.id === value));

	// « Nouveau… » choisi, ou nom en cours de frappe : le champ de saisie reste là même quand le texte
	// passe par un nom de la liste (« musique » en tapant « musique 2 »).
	let creating = $state(false);
	let newName = $state<HTMLInputElement>();
	async function chooseNew() {
		creating = true;
		await tick();
		newName?.select(); // le premier caractère tapé remplace l'ancien nom
	}
</script>

{#if field.type === 'text'}
	{#if field.multiline}
		<textarea
			value={(value as string) ?? ''}
			placeholder={field.placeholder}
			oninput={(e) => onChange(e.currentTarget.value)}></textarea>
	{:else}
		<input
			type="text"
			value={(value as string) ?? ''}
			placeholder={field.placeholder}
			oninput={(e) => onChange(e.currentTarget.value)}
		/>
	{/if}
{:else if field.type === 'number'}
	<!-- Valeur absente : champ VIDE, pas 0 (cf. .dev/BUGS.md BUG-036). Un 0 d'office sur un
	     champ qui déclare `min: 1` rend le formulaire invalide sans rien afficher, et il
	     empêche d'exprimer « pas de valeur » là où le backend la déduit. -->
	<input
		type="number"
		min={field.min}
		max={field.max}
		value={typeof value === 'number' ? value : ''}
		oninput={(e) => onChange(e.currentTarget.value === '' ? null : Number(e.currentTarget.value))}
	/>
{:else if field.type === 'bool'}
	<input
		type="checkbox"
		checked={Boolean(value)}
		onchange={(e) => onChange(e.currentTarget.checked)}
	/>
{:else if field.type === 'select'}
	<select
		value={(value as string) ?? field.options?.[0]}
		onchange={(e) => onChange(e.currentTarget.value)}
	>
		{#each field.options ?? [] as option (option)}
			<option value={option}>{field.optionLabels?.[option] ?? option}</option>
		{/each}
	</select>
{:else if field.type === 'color'}
	<input
		type="color"
		value={(value as string) ?? '#3b82f6'}
		oninput={(e) => onChange(e.currentTarget.value)}
	/>
{:else if field.type === 'json' && field.columns}
	<div class="python-field">
		{#if tableRows}
			<button
				type="button"
				class="btn btn-secondary expand-btn"
				onclick={() => tableDialog?.showModal()}
				>⤢ Éditer le tableau ({tableRows.length} ligne{tableRows.length > 1 ? 's' : ''})</button
			>
		{/if}
		<button
			type="button"
			class="btn btn-secondary expand-btn"
			onclick={() => jsonDialog?.showModal()}>⤢ Éditer le JSON</button
		>
	</div>
	{#if tableRows}
		<dialog class="python-dialog" bind:this={tableDialog}>
			<div class="python-dialog-header">
				<strong>{field.label}</strong>
				<button type="button" class="icon-btn" onclick={() => tableDialog?.close()}>✕</button>
			</div>
			{#if field.hint}<p class="dialog-hint">{field.hint}</p>{/if}
			<table class="grid">
				<thead>
					<tr>
						{#each field.columns ?? [] as col (col.key)}<th>{col.label}</th>{/each}
						<th></th>
					</tr>
				</thead>
				<tbody>
					{#each tableRows as row, i (i)}
						<tr>
							{#each field.columns ?? [] as col (col.key)}
								<td>
									{#if col.type === 'select'}
										<select
											value={String(row[col.key] ?? '')}
											onchange={(e) => setCell(i, col, e.currentTarget.value)}
										>
											{#each col.options ?? [] as opt (opt)}<option value={opt}>{opt}</option
												>{/each}
										</select>
									{:else}
										<input
											type={col.type === 'number' ? 'number' : 'text'}
											value={String(row[col.key] ?? '')}
											oninput={(e) => setCell(i, col, e.currentTarget.value)}
											onchange={(e) => (e.currentTarget.value = String(row[col.key] ?? ''))}
										/>
									{/if}
								</td>
							{/each}
							<td><button type="button" class="icon-btn" onclick={() => removeRow(i)}>✕</button></td
							>
						</tr>
					{/each}
				</tbody>
			</table>
			<button type="button" class="btn btn-secondary" onclick={addRow}>+ Ligne</button>
		</dialog>
	{/if}
	<dialog class="python-dialog" bind:this={jsonDialog} onclose={() => (jsonDraft = null)}>
		<div class="python-dialog-header">
			<strong>{field.label}</strong>
			<button type="button" class="icon-btn" onclick={() => jsonDialog?.close()}>✕</button>
		</div>
		{#if field.hint}<p class="dialog-hint">{field.hint}</p>{/if}
		<CodeEditor language="json" value={jsonText} onChange={onJsonInput} height="60vh" />
		{#if jsonInvalid}<span class="empty-hint"
				>JSON invalide : la dernière valeur valide est conservée.</span
			>{/if}
	</dialog>
{:else if field.type === 'json'}
	<textarea
		class="mono"
		value={jsonText}
		placeholder={field.placeholder}
		oninput={(e) => onJsonInput(e.currentTarget.value)}></textarea>
{:else if field.type === 'python'}
	<div class="python-field">
		<CodeEditor value={(value as string) ?? ''} onChange={(v) => onChange(v)} height="220px" />
		<button
			type="button"
			class="btn btn-secondary expand-btn"
			onclick={() => pythonDialog?.showModal()}>⤢ Agrandir</button
		>
	</div>
	<dialog
		bind:this={pythonDialog}
		class="python-dialog"
		onclick={(e) => {
			if (e.target === pythonDialog) pythonDialog?.close();
		}}
	>
		<div class="python-dialog-header">
			<strong>{field.label}</strong>
			<button type="button" class="icon-btn" onclick={() => pythonDialog?.close()}>×</button>
		</div>
		<CodeEditor value={(value as string) ?? ''} onChange={(v) => onChange(v)} height="70vh" />
	</dialog>
{:else if field.type === 'ref' && field.multi}
	<select
		multiple
		onchange={(e) =>
			onChange(Array.from(e.currentTarget.selectedOptions).map((o) => coerceId(o.value)))}
	>
		{#each rows as row (row.id)}
			<option value={row.id} selected={selected.includes(row.id)}>{row.name}</option>
		{/each}
	</select>
	{#if rows.length === 0}
		<span class="empty-hint">Rien à choisir pour l'instant.</span>
	{/if}
{:else if field.type === 'ref'}
	<select
		value={creating ? NEW : isKnownRef ? value : ''}
		onchange={(e) => {
			if (e.currentTarget.value === NEW) return void chooseNew();
			creating = false;
			onChange(coerceId(e.currentTarget.value));
		}}
	>
		<option value="">— choisir —</option>
		{#each rows as row (row.id)}
			<option value={row.id}>{row.name}</option>
		{/each}
		{#if field.creatable}
			<option value={NEW}>Nouveau…</option>
		{/if}
	</select>
	{#if field.creatable && (creating || !isKnownRef)}
		<input
			bind:this={newName}
			type="text"
			value={(value as string) ?? ''}
			placeholder={field.placeholder}
			oninput={(e) => {
				creating = true;
				onChange(e.currentTarget.value);
			}}
		/>
	{/if}
	{#if rows.length === 0 && !field.creatable}
		<span class="empty-hint">Rien à choisir pour l'instant.</span>
	{/if}
{:else if fieldComponent(field.type)}
	{@const PackField = fieldComponent(field.type)}
	<PackField {field} {value} {onChange} />
{:else}
	<input
		type="text"
		value={(value as string) ?? ''}
		placeholder={field.placeholder}
		oninput={(e) => onChange(e.currentTarget.value)}
	/>
{/if}

<style>
	input,
	select,
	textarea {
		font-size: 13px;
		padding: 6px 8px;
		border-radius: 6px;
		border: 1px solid var(--border-subtle);
		background: var(--surface-2);
		color: var(--text-primary);
		width: 100%;
	}
	input[type='checkbox'] {
		width: auto;
	}
	textarea {
		min-height: 72px;
		resize: vertical;
	}
	textarea.mono {
		font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
		font-size: 12px;
	}
	select[multiple] {
		min-height: 88px;
	}
	.empty-hint {
		font-size: 11px;
		color: var(--text-hint);
	}
	.python-field {
		display: flex;
		flex-direction: column;
		gap: 6px;
	}
	.expand-btn {
		align-self: flex-start;
	}
	.python-dialog {
		width: min(900px, 90vw);
		border: 1px solid var(--border-subtle);
		border-radius: 10px;
		background: var(--surface-1);
		color: var(--text-primary);
		padding: 12px;
	}
	.python-dialog::backdrop {
		background: rgba(0, 0, 0, 0.5);
	}
	.icon-btn {
		flex-shrink: 0;
		width: 24px;
		height: 24px;
		line-height: 1;
		padding: 0;
		border-radius: 5px;
		border: 1px solid var(--border-subtle);
		background: var(--surface-2);
		color: var(--text-secondary);
		cursor: pointer;
	}
	.dialog-hint {
		font-size: 12px;
		color: var(--text-hint);
		margin: 0 0 8px;
	}
	.grid {
		width: 100%;
		border-collapse: separate;
		border-spacing: 4px;
		margin-bottom: 8px;
	}
	.grid th {
		font-size: 11px;
		text-align: left;
		color: var(--text-secondary);
	}
	.python-dialog-header {
		display: flex;
		justify-content: space-between;
		align-items: center;
		margin-bottom: 8px;
	}
</style>
