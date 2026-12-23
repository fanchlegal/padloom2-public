import asyncio
import json
import logging

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from sqlmodel import Session

import live
import extensions
from blocks.view_init import run_init_script
from db import get_session
from services.views import get_view

router = APIRouter()
_logger = logging.getLogger("routers.live")
# Les vues dont le script de démarrage a tourné depuis que CE serveur est lancé.
_started: set[int] = set()


@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket, session: Session = Depends(get_session)) -> None:
    await live.connect(websocket)
    try:
        while True:
            # `receive_text()` peut lever `RuntimeError` (pas `WebSocketDisconnect`)
            # si le client s'est déconnecté PENDANT le `to_thread` ci-dessous
            # (ex. onglet fermé/rechargé pendant une resynchro LED encore en
            # cours) — cf. .dev/BUGS.md BUG-025 : cette exception non
            # attrapée plantait tout le process (traceback réel observé par
            # François, process relancé par launchd juste après).
            try:
                raw = await websocket.receive_text()
            except RuntimeError:
                break
            # Seul message client attendu : le Player déclare quelle Vue il
            # affiche (cf. live.py::set_active_view) — tout le reste est
            # ignoré sans erreur, ce canal reste tolérant (pas de protocole
            # strict côté client à maintenir en synchro).
            try:
                data = json.loads(raw)
            except ValueError:
                continue
            if data.get("type") == "hello" and isinstance(data.get("view_id"), int):
                view_id = data["view_id"]
                # Avant de l'enregistrer : cette vue avait-elle déjà au moins un
                # Player connecté ? Sert à ne lancer `init_script` qu'à la
                # transition 0 → 1 (VIEW-INIT-01), pas à chaque reconnexion d'un
                # 2e écran déjà sur la même vue ni à chaque "hello" redondant.
                view_was_active = view_id in live.active_view_ids()
                live.set_active_view(websocket, view_id)
                # Un écran qui revient d'une coupure (`again`) n'ouvre pas la vue : relancer son script
                # en plein spectacle remettrait son état de départ. Après un redémarrage du serveur
                # si, l'état que ce script avait posé est perdu.
                if not view_was_active and not (data.get("again") and view_id in _started):
                    _started.add(view_id)
                    try:
                        await run_init_script(session, get_view(session, view_id))
                    except Exception:
                        _logger.warning("init_script (hello, view=%s) échoué", view_id, exc_info=True)
                # Un Player qui s'ouvre (ou se reconnecte) doit retrouver son matériel
                # dans le bon état sans attendre un événement fortuit — LEDs physiques
                # (BUG-019), position des faders déjà bougés (BUG-029). Le noyau ne sait
                # pas ce qu'il y a à remettre en état : il prévient, chaque pack agit.
                #
                # `asyncio.to_thread` : un envoi MIDI réel est bloquant et ne doit jamais
                # tourner sur la boucle asyncio (BUG-008/BUG-020). Best-effort — un
                # contrôleur muet ne doit pas faire échouer la connexion WS du Player.
                await asyncio.to_thread(extensions.emit, "view_shown", session, view_id)
    except WebSocketDisconnect:
        pass
    finally:
        live.disconnect(websocket)
