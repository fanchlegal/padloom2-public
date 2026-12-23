<script lang="ts">
	import { signalsApi, type Network, type Post } from '../api';
	import { onlyHere } from './address';
	import { qr } from './qr';

	// Sur un ordinateur : de quoi ouvrir chaque poste sur un téléphone, sans rien taper.
	let {
		posts,
		failed,
		address,
		refresh
	}: {
		posts: Post[] | null;
		failed: string;
		address: (p: Post) => string;
		refresh: () => void;
	} = $props();

	const PATH = '/p/signaux';
	const local = onlyHere(location.hostname);

	/** Derrière `localhost`, le téléphone se chercherait lui-même : le serveur donne l'adresse réseau. */
	let network = $state<Network | null>(null);
	let unknown = $state('');
	const origin = $derived(
		!local ? location.origin : network?.port ? `http://${network.ip}:${network.port}` : ''
	);
	const several = $derived(new Set(posts?.map((p) => p.projet_id)).size > 1);

	async function find() {
		if (!local) return;
		try {
			// En HTTPS sur `localhost`, le certificat ne vaudrait pas pour l'adresse réseau.
			network = await signalsApi.network(
				location.protocol === 'http:' ? Number(location.port || 80) : 0
			);
			unknown = '';
		} catch (e) {
			unknown = (e as Error).message;
		}
	}
	$effect(() => {
		find();
	});

	/** Le réseau ou les postes ont pu changer pendant qu'on était ailleurs. */
	function back() {
		if (document.hidden) return;
		refresh();
		find();
	}

	const draw = (cells: boolean[][]) =>
		cells
			.flatMap((row, y) => row.map((dark, x) => (dark ? `M${x + 4} ${y + 4}h1v1h-1z` : '')))
			.join('');
</script>

<svelte:document onvisibilitychange={back} />

<div class="page">
	<div class="page-header"><h1>Signaux</h1></div>

	{#if failed || unknown}
		<p class="bad" role="alert">{failed || unknown}</p>
		<button type="button" class="btn btn-secondary" onclick={back}>Réessayer</button>
	{:else if posts?.length === 0}
		<p>Aucun poste. Pose un widget « Signal » dans une vue et donne-lui un nom.</p>
	{:else if posts}
		{#if origin}
			<p>
				Scanne le code du poste avec le téléphone des coulisses, sur le même réseau. À la main :
				<strong class="typed">{origin}{PATH}</strong>
			</p>
		{:else if network}
			<p class="bad" role="alert">
				{#if network.ip}
					Les téléphones ne peuvent pas joindre padloom2 : relance-le avec l’option
					<code>--host 0.0.0.0</code>.
				{:else}
					Cet ordinateur n’est relié à aucun réseau : relie-le à celui des téléphones.
				{/if}
			</p>
		{/if}
		<ul>
			{#each posts as p (`${p.projet_id}/${p.nom}`)}
				{@const cells = origin ? qr(origin + PATH + address(p)) : null}
				<li>
					<a href={address(p)}>
						{#if cells}
							{@const side = cells.length + 8}
							<svg viewBox="0 0 {side} {side}" role="img" aria-label="QR code du poste {p.nom}">
								<rect width={side} height={side} fill="#fff" />
								<path d={draw(cells)} fill="#000" />
							</svg>
						{/if}
						<span class="name">{p.nom}</span>
						{#if several}<small>{p.projet}</small>{/if}
					</a>
				</li>
			{/each}
		</ul>
	{/if}
</div>

<style>
	.page {
		flex: 1;
		padding: 24px;
		font-size: 15px;
	}
	p {
		margin: 0 0 20px;
	}
	.typed {
		display: block;
		margin-top: 4px;
		font-family: var(--font-mono);
		font-size: 22px;
		font-weight: 500;
		overflow-wrap: anywhere;
		user-select: all;
	}
	.bad {
		color: var(--red);
	}
	ul {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(min(100%, 320px), 1fr));
		gap: 20px;
		max-width: 1500px;
		margin: 0;
		padding: 0;
		list-style: none;
	}
	a {
		display: flex;
		flex-direction: column;
		height: 100%;
		max-width: 440px;
		padding: 16px;
		border: 1px solid var(--border-subtle);
		border-radius: var(--radius);
		background: var(--surface-1);
		color: var(--text-primary);
		text-decoration: none;
	}
	a:hover {
		border-color: var(--accent);
	}
	svg {
		display: block;
		width: 100%;
		margin-bottom: 14px;
		border-radius: 8px;
		shape-rendering: crispEdges;
	}
	.name {
		font-family: var(--font-display);
		font-size: 32px;
		font-weight: 700;
		line-height: 1.15;
		text-align: center;
		overflow-wrap: anywhere;
	}
	small {
		margin-top: 4px;
		font-size: 15px;
		text-align: center;
		color: var(--text-secondary);
	}
</style>
