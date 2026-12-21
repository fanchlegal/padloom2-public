import adapter from '@sveltejs/adapter-static';

/** @type {import('@sveltejs/kit').Config} */
export default {
	compilerOptions: {
		// Mode runes pour tout le projet, sauf les libs. À retirer en Svelte 6.
		runes: ({ filename }) => (filename.split(/[/\\]/).includes('node_modules') ? undefined : true)
	},
	kit: {
		// SPA servie par le backend (FastAPI) : toute URL inconnue reçoit index.html.
		adapter: adapter({ fallback: 'index.html' }),
		alias: {
			// Le frontend d'un pack vit dans `packs/<nom>/`, à côté de son backend : un pack est
			// UN dossier contenant tout ce qu'il apporte (cf. CAHIER_DES_CHARGES.md §3.2).
			// `vite.config.ts` autorise en plus la lecture au-dessus de la racine Vite.
			$packs: '../packs'
		}
	}
};
