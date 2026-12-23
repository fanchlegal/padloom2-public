// Le canal `/ws`, rouvert tout seul après une coupure (BUG-113).
//
// Wifi perdu, le navigateur croit la liaison ouverte tant qu'il n'a rien à envoyer. D'où l'envoi régulier,
// que le serveur ignore : s'il a déjà raccroché, sa réponse ferme la liaison, et on en ouvre une autre.
// ponytail: une panne de réseau côté serveur seul se voit après un délai de l'ordre de la coupure. Un
// accusé de réception irait plus vite, mais le serveur se tait pendant un script de démarrage.

const RETRY_MS = 1000;
const PING_MS = 5000;

/** `opened` à chaque ouverture ; `again` est vrai dès la deuxième : relire alors ce qu'on a pu manquer.
 *  Rend l'arrêt. */
export function openLive(
	// eslint-disable-next-line @typescript-eslint/no-explicit-any
	receive: (message: any) => void,
	opened?: (send: (message: object) => void, again: boolean) => void
): () => void {
	let ws: WebSocket;
	let timer: ReturnType<typeof setTimeout> | undefined;
	let again = false;

	function connect() {
		clearTimeout(timer);
		const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
		const socket = (ws = new WebSocket(`${protocol}//${location.host}/ws`));
		// Sans réseau, une ouverture peut rester en l'air une minute ou plus.
		timer = setTimeout(reopen, PING_MS);
		socket.onopen = () => {
			if (ws !== socket) return;
			clearTimeout(timer);
			opened?.((message) => socket.send(JSON.stringify(message)), again);
			again = true;
		};
		socket.onmessage = (event) => {
			if (ws === socket) receive(JSON.parse(event.data));
		};
		socket.onclose = () => {
			if (ws !== socket) return;
			clearTimeout(timer);
			timer = setTimeout(connect, RETRY_MS);
		};
	}

	function reopen() {
		const old = ws;
		connect();
		old.close();
	}

	function ping() {
		if (ws.readyState === WebSocket.OPEN) ws.send('{}');
	}

	connect();
	const pings = setInterval(ping, PING_MS);
	window.addEventListener('online', reopen);
	// Une tablette qu'on rallume : ses minuteries étaient arrêtées.
	document.addEventListener('visibilitychange', ping);

	return () => {
		clearInterval(pings);
		clearTimeout(timer);
		window.removeEventListener('online', reopen);
		document.removeEventListener('visibilitychange', ping);
		ws.onclose = ws.onmessage = ws.onopen = null;
		ws.close();
	};
}
