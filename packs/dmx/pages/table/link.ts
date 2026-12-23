import type { Order } from './table';

/** Une lumière notée avant un redémarrage du serveur. */
export interface PastLight {
	/** Secondes depuis 1970, à l'heure du serveur. La désigne aussi. */
	date: number;
	/** Combien de canaux étaient allumés, tous périphériques ensemble. */
	canaux: number;
	general: number;
}

/** L'état complet, envoyé à chaque changement et au moins toutes les deux secondes. */
export interface TableState {
	/** Ce qui sort, après le général. */
	sortie: number[];
	/** Ce qui est demandé, avant le général : la position des faders. */
	demande: number[];
	/** device_id -> canaux bougés depuis cette page, que rien n'a repris depuis. */
	tenus: Record<string, number[]>;
	general: number;
	aveugle: boolean;
	/** Les lumières qu'on peut remettre, la plus récente d'abord. */
	avant: PastLight[];
	/** Dernier ordre exécuté. */
	recu: number;
	erreur: string;
}

const RETRY_MS = 1000;
const SILENCE_MS = 6000;

/** Suit un univers. Un silence trop long veut dire que la liaison est morte, même si le navigateur la
 *  croit ouverte (wifi perdu) : on en ouvre alors une autre. */
export function follow(
	deviceId: number,
	receive: (state: TableState) => void,
	lost: () => void
): { send: (order: Order) => void; stop: () => void } {
	let ws: WebSocket;
	let heard = 0;
	let retry: ReturnType<typeof setTimeout> | undefined;

	function connect() {
		clearTimeout(retry);
		heard = Date.now();
		const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
		const socket = (ws = new WebSocket(`${protocol}//${location.host}/ws/dmx/table/${deviceId}`));
		socket.onmessage = (e) => {
			if (ws !== socket) return;
			heard = Date.now();
			receive(JSON.parse(e.data));
		};
		socket.onclose = () => {
			if (ws !== socket) return;
			lost();
			retry = setTimeout(connect, RETRY_MS);
		};
	}

	connect();
	const watch = setInterval(() => {
		if (Date.now() - heard < SILENCE_MS) return;
		const dead = ws;
		lost();
		connect();
		dead.close();
	}, RETRY_MS);

	return {
		send: (order) => {
			if (ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify(order));
		},
		stop: () => {
			clearInterval(watch);
			clearTimeout(retry);
			ws.onclose = ws.onmessage = null;
			ws.close();
		}
	};
}
