// À la racine et non dans `frontend/` : les packs (`packs/*/…`) contiennent aussi du
// Svelte et du TypeScript, et la découverte de config de prettier remonte les dossiers
// depuis le fichier formaté — depuis `packs/`, elle ne trouvait rien (R4b).
/** @type {import("prettier").Config} */
const config = {
	useTabs: true,
	singleQuote: true,
	trailingComma: 'none',
	printWidth: 100,
	plugins: ['prettier-plugin-svelte'],
	overrides: [{ files: '*.svelte', options: { parser: 'svelte' } }]
};

export default config;
