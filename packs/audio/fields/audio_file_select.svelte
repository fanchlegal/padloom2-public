<script lang="ts">
	import type { FieldProps } from '$lib/fields/registry';

	import AudioFilePicker from '../ui/AudioFilePicker.svelte';

	// Rendu du type de champ `audio_file_select`, apporté par ce pack. C'est un navigateur
	// d'arborescence avec envoi de fichier, pas une liste : il ne rentre pas dans le type `ref`
	// (cf. DEC-78, où il était resté une exception dans le noyau jusqu'à R4b).
	let { value, onChange }: FieldProps = $props();
</script>

<AudioFilePicker value={(value as string) ?? ''} onSelect={(p) => onChange(p)} />
