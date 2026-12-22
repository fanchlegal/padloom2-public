// La liaison avec `/ws/projection…`. Le serveur envoie l'état entier à chaque changement, et au
// moins toutes les deux secondes : un silence plus long veut dire que la liaison est morte, même
// si le navigateur la croit ouverte (câble débranché, wifi perdu). On en ouvre alors une autre.

const RETRY_MS = 1000;
const SILENCE_MS = 6000;

/** `receive` reçoit chaque état ; `first` : le premier d'une connexion. `report` dit à la régie où en
 *  est l'écran : il part après chaque état reçu, et tout de suite avec `tell`. Sans lui, on regarde
 *  sans rendre compte. `lost` : la liaison vient de se perdre. */
export function follow<T>(
	path: string,
	receive: (state: T, first: boolean) => void,
	report?: () => object,
	lost?: () => void
): { stop: () => void; tell: () => void } {
	let ws: WebSocket;
	let heard = 0;
	let retry: ReturnType<typeof setTimeout> | undefined;

	const tell = () => {
		if (report && ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify(report()));
	};

	function connect() {
		clearTimeout(retry);
		heard = Date.now();
		let first = true;
		const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
		const socket = (ws = new WebSocket(`${protocol}//${location.host}${path}`));
		socket.onmessage = (e) => {
			if (ws !== socket) return;
			heard = Date.now();
			receive(JSON.parse(e.data), first);
			first = false;
			tell();
		};
		socket.onclose = () => {
			if (ws !== socket) return;
			lost?.();
			retry = setTimeout(connect, RETRY_MS);
		};
	}

	connect();
	const watch = setInterval(() => {
		if (Date.now() - heard < SILENCE_MS) return;
		const dead = ws;
		lost?.();
		connect();
		dead.close();
	}, RETRY_MS);

	return {
		tell,
		stop: () => {
			clearInterval(watch);
			clearTimeout(retry);
			ws.onclose = ws.onmessage = null;
			ws.close();
		}
	};
}
