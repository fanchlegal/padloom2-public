<script lang="ts">
	import { onDestroy, onMount } from 'svelte';
	import { EditorView, basicSetup } from 'codemirror';
	import { autocompletion } from '@codemirror/autocomplete';
	import { globalCompletion, localCompletionSource, python } from '@codemirror/lang-python';
	import { json } from '@codemirror/lang-json';
	import { oneDark } from '@codemirror/theme-one-dark';
	import { plCompletionSource } from '$lib/blocks/pl-api-completions';

	let {
		value,
		onChange,
		height = '75vh',
		language = 'python',
		readonly = false
	}: {
		value: string;
		onChange?: (value: string) => void;
		height?: string;
		language?: 'python' | 'json';
		readonly?: boolean;
	} = $props();

	let container: HTMLDivElement;
	let view: EditorView | undefined;

	onMount(() => {
		view = new EditorView({
			doc: value,
			parent: container,
			extensions: [
				basicSetup, // inclut la coloration et l'auto-indentation
				...(language === 'json'
					? [json()]
					: [
							python(),
							// Remplace l'autocomplétion par défaut de basicSetup pour y ajouter l'API
							// pl.* (cf. backend/blocks/pl.py) sans perdre les complétions Python natives
							// (mots-clés, variables locales) — toutes les sources sont combinées.
							autocompletion({
								override: [plCompletionSource, localCompletionSource, globalCompletion]
							})
						]),
				oneDark,
				EditorView.editable.of(!readonly),
				EditorView.updateListener.of((update) => {
					if (update.docChanged) onChange?.(update.state.doc.toString());
				})
			]
		});
	});

	onDestroy(() => view?.destroy());

	// Resynchronise l'éditeur quand `value` change depuis l'extérieur (sélection
	// d'un autre bloc, duplication...) — pas pour les frappes normales, où `value`
	// (mis à jour via onChange) est déjà identique au doc courant de CodeMirror.
	$effect(() => {
		if (view && value !== view.state.doc.toString()) {
			view.dispatch({ changes: { from: 0, to: view.state.doc.length, insert: value } });
		}
	});
</script>

<div class="editor" bind:this={container} style:height></div>

<style>
	.editor {
		border-radius: 8px;
		border: 1px solid var(--border-visible);
		/* Redimensionnable à la souris (poignée en bas à droite) — hauteur de
		   départ plus généreuse qu'avant, plafonnée par la hauteur de l'écran
		   pour rester utilisable sur un petit viewport. */
		resize: vertical;
		overflow: auto;
		height: 75vh;
		min-height: 200px;
		max-height: 90vh;
	}
	:global(.cm-editor) {
		font-family: ui-monospace, monospace;
		font-size: 13px;
		height: 100%;
	}
	:global(.cm-scroller) {
		overflow: auto;
	}
</style>
