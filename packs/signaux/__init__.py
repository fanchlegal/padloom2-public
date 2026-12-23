"""Pack Signaux : prévenir les coulisses sans parler.

La régie pose un widget *Signal* par poste (« Cour », « Jardin »). Un téléphone ouvre `/p/signaux`,
choisit son poste, et tout son écran sert de signal. `signals.py` tient les signaux et les pages
ouvertes. Le widget *Messages* échange des messages tout prêts entre deux écrans (`messages.py`).
`router.py` ne fait que les brancher. N'importe aucun autre pack.
"""

from . import router


def setup(app) -> None:
    # Pas de `panic` : il coupe la lumière et le son. Effacer un « Prépare-toi » au même moment ferait
    # croire aux coulisses que le top est annulé.
    if app is not None:
        app.include_router(router.router)
        app.include_router(router.live_router)
