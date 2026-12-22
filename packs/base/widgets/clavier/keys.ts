/** Une touche et le pad qu'elle lance. `pad` = numéro du pad dans la vue (`local_no`), pas son id :
 *  il reste juste quand la vue est dupliquée, restaurée ou importée. */
export interface KeyLine {
	id: string;
	/** La touche physique (`KeyboardEvent.code`) : ni Maj ni Verr. Maj ne la changent. */
	code: string;
	/** Son nom affiché, lu au moment où on l'a apprise. */
	name: string;
	pad: number | null;
}

type KeyInfo = Pick<
	KeyboardEvent,
	'key' | 'code' | 'repeat' | 'ctrlKey' | 'metaKey' | 'altKey' | 'isComposing'
>;

const NAMES: Record<string, string> = {
	' ': 'Espace',
	Enter: 'Entrée',
	ArrowUp: '↑',
	ArrowDown: '↓',
	ArrowLeft: '←',
	ArrowRight: '→',
	PageUp: 'Page précédente',
	PageDown: 'Page suivante',
	Home: 'Début',
	End: 'Fin',
	Backspace: 'Retour arrière',
	Delete: 'Suppr'
};

// Échap annule l'apprentissage et quitte le plein écran, Tab déplace le focus ; les autres ne font
// rien seules.
const REFUSED = /^(Escape|Tab|Shift|Control|Alt|AltGraph|Meta|CapsLock|NumLock|Fn|Unidentified)$/;

const hasModifier = (e: KeyInfo) => e.ctrlKey || e.metaKey || e.altKey;
// Certaines télécommandes envoient une touche sans `code`.
const codeOf = (e: KeyInfo) => e.code || e.key;

/** La touche à retenir pendant l'apprentissage, ou `null` si elle ne peut pas servir. */
export function learn(e: KeyInfo): { code: string; name: string } | null {
	if (e.repeat || hasModifier(e) || REFUSED.test(e.key)) return null;
	const code = codeOf(e);
	// « Dead » : l'accent circonflexe et ses semblables, dont le navigateur ne donne pas le signe.
	const name = e.key === 'Dead' ? code : (NAMES[e.key] ?? e.key.toUpperCase());
	return { code, name: code.startsWith('Numpad') ? `${name} (pavé num.)` : name };
}

/** La ligne visée par une frappe, ou `undefined` si le navigateur doit la garder pour lui. */
export function lineFor(lines: KeyLine[], e: KeyInfo, typing: boolean): KeyLine | undefined {
	if (typing || e.isComposing || hasModifier(e)) return undefined;
	return lines.find((l) => l.code === codeOf(e));
}

/** Est-on en train d'écrire ? Une case à cocher ou un curseur ne comptent pas : on les a touchés à
 *  la souris, et la touche suivante est bien pour le pad. */
export function isTyping(
	el: { tagName?: string; type?: string; isContentEditable?: boolean } | null
): boolean {
	if (!el) return false;
	if (el.isContentEditable || el.tagName === 'TEXTAREA' || el.tagName === 'SELECT') return true;
	return (
		el.tagName === 'INPUT' &&
		!/^(checkbox|radio|range|button|submit|reset|color|file|image)$/.test(el.type ?? '')
	);
}
