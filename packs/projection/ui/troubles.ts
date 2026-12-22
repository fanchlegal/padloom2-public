import type { Trouble } from './camera';

/** Ce qu'on lit quand la caméra ne vient pas : en régie, et dans le réglage de l'écran. */
export const TROUBLES: Record<Trouble, string> = {
	http: 'Caméra impossible : ouvre l’écran en localhost ou en HTTPS',
	autoriser: 'Caméra pas autorisée : dans l’écran, garde C appuyée, puis « Préparer la caméra »',
	refusee: 'Caméra refusée par le navigateur ou par l’ordinateur',
	absente: 'Caméra absente ou débranchée',
	muette: 'La caméra ne répond pas : un autre logiciel l’utilise peut-être'
};
