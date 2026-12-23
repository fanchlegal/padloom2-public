import { ServerClock } from './clock.ts';

// La liaison avec `/ws/signaux/…`. Le serveur envoie l'état entier à chaque changement, et au moins
// toutes les secondes : un silence plus long veut dire que la liaison est morte, même si le navigateur
// la croit ouverte (wifi perdu). On en ouvre alors une autre. (Recopié du pack Projection, avec l'heure
// du serveur en plus : un état arrivé en retard compte comme un silence.)

const RETRY_MS = 1000;
const SILENCE_MS = 4000;

export interface Link {
	/** Envoie si la liaison est ouverte ; sinon le message est perdu, jamais gardé pour plus tard. */
	send: (message: object) => void;
	/** L'heure du serveur maintenant, en secondes. */
	now: () => number;
	stop: () => void;
}

export function follow<T extends { t: number }>(
	path: string,
	receive: (state: T) => void,
	lost: () => void
): Link {
	let ws: WebSocket;
	let clock: ServerClock;
	let heard = 0;
	let retry: ReturnType<typeof setTimeout> | undefined;

	function connect() {
		clearTimeout(retry);
		heard = Date.now();
		clock = new ServerClock();
		const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
		const socket = (ws = new WebSocket(`${protocol}//${location.host}${path}`));
		socket.onmessage = (e) => {
			if (ws !== socket) return;
			const state = JSON.parse(e.data) as T;
			if (!clock.fresh(state.t, Date.now())) return;
			heard = Date.now();
			receive(state);
		};
		socket.onclose = () => {
			if (ws !== socket) return;
			lost();
			retry = setTimeout(connect, RETRY_MS);
		};
	}

	function check() {
		if (Date.now() - heard < SILENCE_MS) return;
		const dead = ws;
		lost();
		connect();
		dead.close();
	}

	connect();
	const watch = setInterval(check, RETRY_MS / 2);
	// Un téléphone qu'on rallume : ses minuteries étaient arrêtées, on n'attend pas la prochaine.
	document.addEventListener('visibilitychange', check);

	return {
		send: (message) => {
			if (ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify(message));
		},
		now: () => clock.at(Date.now()),
		stop: () => {
			clearInterval(watch);
			clearTimeout(retry);
			document.removeEventListener('visibilitychange', check);
			ws.onclose = ws.onmessage = null;
			ws.close();
		}
	};
}

/** `crypto.randomUUID` n'existe qu'en HTTPS ou en localhost, et le téléphone est souvent en HTTP. */
export const newId = () => Math.random().toString(36).slice(2) + Date.now().toString(36);
