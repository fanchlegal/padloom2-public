<script lang="ts">
	import type { TriggerExtraProps } from '$lib/packs/components';

	// Horaire qui déclenche ce widget — stocké dans les données du nœud Déclencheur, comme
	// l'adresse OSC. `data` est optionnel sur un nœud : ne jamais le supposer présent.
	let { data, onChange }: TriggerExtraProps = $props();

	const values = $derived(data ?? {});
	const every = $derived((values.schedule_every as number | undefined) ?? '');
	const at = $derived((values.schedule_at as string | undefined) ?? '');
	const days = $derived((values.schedule_days as number[] | undefined) ?? []);
	const DAYS = ['Lun', 'Mar', 'Mer', 'Jeu', 'Ven', 'Sam', 'Dim'];

	// Un champ vide retire la clé : le nœud ne garde que ce qui est réglé.
	function set(key: string, value: unknown) {
		const next = { ...values, [key]: value };
		if (value === '' || value === undefined || (Array.isArray(value) && value.length === 0)) {
			delete next[key];
		}
		onChange(next);
	}

	function toggleDay(day: number) {
		set('schedule_days', days.includes(day) ? days.filter((d) => d !== day) : [...days, day]);
	}
</script>

<div class="schedule">
	<span class="field-label">Planifié</span>
	<label>
		Toutes les
		<input
			type="number"
			min="1"
			placeholder="—"
			value={every}
			oninput={(e) => set('schedule_every', e.currentTarget.value === '' ? '' : Number(e.currentTarget.value))}
		/>
		secondes
	</label>
	<label>
		À
		<input type="time" value={at} oninput={(e) => set('schedule_at', e.currentTarget.value)} />
	</label>
	{#if at}
		<div class="days">
			{#each DAYS as label, day (day)}
				<button type="button" class="btn" class:btn-primary={days.includes(day)} onclick={() => toggleDay(day)}>
					{label}
				</button>
			{/each}
		</div>
	{/if}
	<p class="hint-text">
		Vide = pas de déclenchement planifié. L'heure est celle du serveur ; sans jour choisi, tous les
		jours. Un déclenchement manqué (serveur arrêté) est sauté.
	</p>
</div>

<style>
	.schedule {
		display: flex;
		flex-direction: column;
		gap: 6px;
		margin-bottom: 14px;
		font-size: 12px;
		color: var(--text-secondary);
	}
	.schedule label {
		display: flex;
		align-items: center;
		gap: 6px;
	}
	.schedule input {
		padding: 8px 10px;
		border-radius: 7px;
		background: var(--surface-2);
		border: 1px solid var(--border-visible);
		color: var(--text-primary);
		font-size: 13px;
	}
	.schedule input[type='number'] {
		width: 80px;
	}
	.days {
		display: flex;
		flex-wrap: wrap;
		gap: 4px;
	}
	.hint-text {
		font-size: 11px;
		color: var(--text-hint);
		line-height: 1.4;
	}
</style>
