import type { Values } from './memory';

const SEND_EVERY_MS = 40;
const RETRY_MS = 1000;

export interface Feedback {
	erreur: string;
	/** Le général, de 0 à 1. */
	general: number;
}

/** Montre une mémoire sur les projecteurs tant que la liaison est ouverte. À la fermeture, voulue ou
 *  non, c'est le serveur qui rend la lumière d'avant : la page n'a rien à envoyer pour ça. */
export function startPreview(
	receive: (feedback: Feedback) => void,
	lost: () => void
): { show: (values: Values) => void; stop: () => void } {
	let ws: WebSocket;
	let latest: Values = {};
	let timer: ReturnType<typeof setTimeout> | undefined;
	let retry: ReturnType<typeof setTimeout> | undefined;

	function send() {
		timer = undefined;
		if (ws.readyState !== WebSocket.OPEN) return;
		const canaux: Record<string, Record<string, number>> = {};
		for (const [key, value] of Object.entries(latest)) {
			const [device, channel] = key.split(':');
			(canaux[device] ??= {})[channel] = value;
		}
		ws.send(JSON.stringify({ canaux }));
	}

	function connect() {
		const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
		ws = new WebSocket(`${protocol}//${location.host}/ws/dmx/preview`);
		ws.onopen = send;
		ws.onmessage = (e) => receive(JSON.parse(e.data));
		ws.onclose = () => {
			lost();
			retry = setTimeout(connect, RETRY_MS);
		};
	}
	connect();

	return {
		show: (values) => {
			latest = values;
			timer ??= setTimeout(send, SEND_EVERY_MS);
		},
		stop: () => {
			clearTimeout(timer);
			clearTimeout(retry);
			ws.onclose = ws.onmessage = null;
			ws.close();
		}
	};
}
