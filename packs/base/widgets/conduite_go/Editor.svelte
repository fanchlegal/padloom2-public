<script lang="ts">
	import type { EditorProps } from '$lib/widgets/registry';
	import Passages from '../conduite/Editor.svelte';

	// Même liste de passages que la Conduite, même fenêtre, même feuille à imprimer.
	let props: EditorProps = $props();
</script>

<Passages {...props} />
