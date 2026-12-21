import { sveltekit } from '@sveltejs/kit/vite';
import { defineConfig, loadEnv } from 'vite';

// La configuration Svelte/SvelteKit (adapter, mode runes, alias `$packs`) vit dans
// `svelte.config.js` : passée en ligne ici, SvelteKit ignore ce fichier et donc l'alias.

// BACKEND_URL : pointe le frontend de dev sur un autre backend (ex. base jetable pour tester sans
// toucher à la prod). `loadEnv(mode, '.', '')` lit aussi les variables d'environnement du processus.
export default defineConfig(({ mode }) => {
	const backend = loadEnv(mode, '.', '').BACKEND_URL ?? 'http://localhost:8000';

	return {
		plugins: [sveltekit()],
		server: {
			// Les packs sont au-dessus de la racine Vite : il faut l'autoriser à les lire.
			fs: { allow: ['..'] },
			proxy: {
				'/api': backend,
				'/ws': { target: backend.replace(/^http/, 'ws'), ws: true },
				// Manifeste d'installation d'un Player : servi par le backend.
				'^/player/[^/]+/manifest\\.json$': backend
			}
		}
	};
});
