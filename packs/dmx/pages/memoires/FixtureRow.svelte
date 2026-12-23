<script lang="ts">
	import type { Fixture } from '../../types';
	import * as m from './memory';

	// Un projecteur de la mémoire : intensité, couleur, et le reste replié.
	let {
		fixture,
		values,
		hues,
		change
	}: {
		fixture: Fixture;
		values: m.Values;
		hues: m.Hues;
		change: (next: m.Values) => void;
	} = $props();

	const LABELS: Record<string, string> = {
		white: 'Blanc',
		amber: 'Ambre',
		uv: 'UV',
		strobe: 'Stroboscope',
		mode: 'Programme',
		speed: 'Vitesse',
		pan: 'Pan',
		tilt: 'Tilt'
	};

	const level = $derived(m.level(fixture, values));
	const others = $derived(m.otherRoles(fixture));
	const beam = $derived(m.look(fixture, values));
	const key = (role: string) => m.channelKey(fixture, role);

	/** L'intensité au moment où on saisit le curseur : au doigt, le navigateur annule le geste quand il
	 *  en fait un défilement de la page. */
	let grabbed: m.Values = {};

	function toggle(role: string, on: boolean) {
		const next = { ...values };
		if (on) next[key(role)] = 0;
		else delete next[key(role)];
		change(next);
	}
</script>

<li>
	<div class="main">
		<span class="dot" style:--hue={beam.hue} style:--level="{beam.level * 100}%"></span>
		<span class="name" title={fixture.name}>{fixture.name}</span>
		{#if m.hasLevel(fixture)}
			<input
				type="range"
				min="0"
				max="100"
				value={level ?? 0}
				aria-label="Intensité de {fixture.name}"
				aria-valuetext={level === null ? 'ne change pas' : level === 0 ? 'éteint' : `${level} %`}
				onpointerdown={() => (grabbed = values)}
				onpointercancel={() => change(grabbed)}
				oninput={(e) => change(m.setLevel(fixture, values, hues, e.currentTarget.valueAsNumber))}
			/>
			<span class="value">
				{level === null ? 'Inchangée' : level === 0 ? 'Éteint' : `${level} %`}
			</span>
		{:else}
			<span class="none">Ni intensité ni couleur</span>
		{/if}
		{#if m.hasColor(fixture)}
			<input
				type="color"
				value={m.colorOf(fixture, values, hues)}
				aria-label="Couleur de {fixture.name}"
				title="Couleur"
				oninput={(e) => change(m.setColor(fixture, values, hues, e.currentTarget.value))}
			/>
		{/if}
		<button
			type="button"
			class="out"
			title="Retirer de la mémoire : son éclairage ne changera pas au rappel"
			aria-label="Retirer {fixture.name} de la mémoire"
			onclick={() => change(m.remove(fixture, values))}>×</button
		>
	</div>
	{#if others.length > 0}
		<details>
			<summary>Autres réglages</summary>
			{#each others as role (role)}
				{@const value = values[key(role)]}
				<div class="other">
					<label>
						<input
							type="checkbox"
							checked={value !== undefined}
							onchange={(e) => toggle(role, e.currentTarget.checked)}
						/>
						{LABELS[role] ?? role}
					</label>
					{#if value === undefined}
						<span class="none">Ne change pas</span>
					{:else}
						<input
							type="range"
							min="0"
							max="255"
							{value}
							aria-label="{LABELS[role] ?? role} de {fixture.name}"
							onpointerdown={() => (grabbed = values)}
							onpointercancel={() => change(grabbed)}
							oninput={(e) => change({ ...values, [key(role)]: e.currentTarget.valueAsNumber })}
						/>
						<span class="value">{value}</span>
					{/if}
				</div>
			{/each}
		</details>
	{/if}
</li>

<style>
	li {
		padding: 8px 0;
		border-top: 1px solid var(--border-subtle);
	}
	.main {
		display: grid;
		grid-template-columns: 24px minmax(90px, 170px) minmax(80px, 1fr) 66px 40px 32px;
		gap: 12px;
		align-items: center;
		min-height: 36px;
	}
	.out {
		grid-column: 6;
	}
	.dot {
		width: 24px;
		height: 24px;
		border-radius: 50%;
		border: 1px solid var(--border-visible);
		background: color-mix(in srgb, var(--hue) var(--level), #08070b);
	}
	.name {
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
		font-size: 13.5px;
	}
	.value {
		font-size: 13px;
		text-align: right;
		font-variant-numeric: tabular-nums;
	}
	.none {
		grid-column: span 2;
		font-size: 12px;
		color: var(--text-hint);
	}
	input[type='range'] {
		width: 100%;
		height: 32px;
		margin: 0;
		accent-color: var(--accent);
		touch-action: pan-y;
	}
	input[type='color'] {
		width: 40px;
		height: 28px;
		padding: 2px;
		border: 1px solid var(--border-visible);
		border-radius: 8px;
		background: var(--surface-2);
		cursor: pointer;
	}
	.out {
		width: 32px;
		height: 32px;
		border: 0;
		border-radius: 8px;
		background: none;
		color: var(--text-hint);
		font-size: 18px;
		cursor: pointer;
	}
	.out:hover {
		color: var(--red);
		background: var(--red-soft);
	}
	details {
		margin: 2px 0 0 36px;
		font-size: 12.5px;
	}
	summary {
		width: fit-content;
		padding: 4px 0;
		color: var(--text-secondary);
		cursor: pointer;
	}
	.other {
		display: grid;
		grid-template-columns: 150px minmax(80px, 1fr) 40px;
		gap: 12px;
		align-items: center;
		max-width: 480px;
		min-height: 34px;
	}
	.other label {
		display: flex;
		gap: 8px;
		align-items: center;
	}
	@media (max-width: 620px) {
		.main {
			grid-template-columns: 24px minmax(0, 1fr) auto auto 32px;
			gap: 4px 10px;
		}
		.main input[type='range'] {
			grid-column: 1 / -1;
			grid-row: 2;
		}
		.main .value {
			grid-column: 3;
		}
		.main input[type='color'] {
			grid-column: 4;
		}
		.out {
			grid-column: 5;
		}
		.other {
			grid-template-columns: 110px minmax(60px, 1fr) 36px;
		}
		details {
			margin-left: 0;
		}
	}
</style>
