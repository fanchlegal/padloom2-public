import type { ConfigField } from '$lib/blocks/node-kinds';
import type { Widget } from '$lib/types';

// Contrat d'un widget (cf. tâche R2). Un widget = un dossier `lib/widgets/<kind>/`
// contenant `meta.ts` (ce fichier décrit sa forme) et `Widget.svelte`. Le registre
// les charge par `import.meta.glob` : ajouter un widget ne touche AUCUN fichier du
// noyau — ni enum, ni migration, ni branche de rendu, ni branche d'inspecteur.

/** Comment le canvas traite ce widget en mode Player. */
export type Interaction =
	/** Déclenche son flow au clic (pad, couleur, light...). */
	| 'trigger'
	/** Piloté au drag/à la frappe : envoie une valeur en continu, pas de clic (slider, xy...). */
	| 'continuous'
	/** Décide lui-même QUAND déclencher son flow (horloge à l'heure dite, minuteur à la fin). */
	| 'autonomous'
	/** Décoratif ou moniteur : aucune interaction, aucun déclenchement. */
	| 'static';

export interface WidgetMeta {
	/** Identifiant stocké en base (`Widget.kind`) — doit être le nom du dossier. */
	kind: string;
	/** Nom affiché dans la palette et l'inspecteur. */
	label: string;
	interaction: Interaction;
	/** Champs de l'inspecteur, rendus par le `FieldRenderer` commun aux blocs (R1). */
	fields: ConfigField[];
	/** Taille par défaut à la pose sur la grille. */
	defaultSpan?: { colspan: number; rowspan: number };
}

/** L'état live que le Player pousse à TOUS les widgets, à charge pour chacun d'y prendre ce
 *  qui le concerne.
 *
 *  `value`, `color` et `command` sont du noyau : ce qu'un bloc pousse vers UN widget, quel que
 *  soit le domaine. Tout le reste vit dans `pack`, une part par pack (`live.pack.dmx`,
 *  `live.pack.audio`…), remplie par le `live.ts` de ce pack — le noyau ne sait pas ce qu'il y a
 *  dedans, et un widget lit celle de son propre pack, dont il connaît la forme (R4b). */
export interface LiveState {
	/** Valeur courante d'un widget continu, poussée par une liaison physique ou un bloc. */
	value?: number;
	/** Couleur poussée par un bloc « Couleur du widget ». */
	color?: string;
	/** Dernière commande reçue du bloc « Commande widget » (`seq` incrémente à chaque envoi). */
	command?: { command: string; payload: unknown; seq: number };
	/** Une part par pack, cf. `lib/live/registry.ts`. */
	pack: Record<string, unknown>;
}

/** Props reçues par TOUT composant de widget, quelle qu'en soit la sorte. Un widget
 *  ne déstructure que ce dont il se sert. */
export interface WidgetProps {
	widget: Widget;
	/** false dans l'éditeur de vue (aperçu inerte), true dans le Player. */
	interactive: boolean;
	live: LiveState;
	/** Widget continu : nouvelle valeur à envoyer au backend. */
	onChange?: (payload: Record<string, unknown>) => void;
	/** Widget autonome : déclenche son flow maintenant. */
	onTrigger?: () => void;
}

export const EMPTY_LIVE: LiveState = { pack: {} };
