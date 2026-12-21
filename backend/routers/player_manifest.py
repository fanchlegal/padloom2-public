from fastapi import APIRouter
from fastapi.responses import JSONResponse

router = APIRouter(tags=["player"])


@router.get("/player/{view_id}/manifest.json", include_in_schema=False)
def player_manifest(view_id: str) -> JSONResponse:
    # Même manifeste que frontend/static/manifest.json, mais démarrant sur ce Player : sinon
    # Android crée le raccourci sur "/" (start_url du manifeste global) au lieu du Player.
    return JSONResponse(
        {
            "name": "padloom2",
            "short_name": "padloom2",
            "id": f"/player/{view_id}",
            "start_url": f"/player/{view_id}",
            "scope": "/",
            "display": "fullscreen",
            "orientation": "any",
            "background_color": "#101218",
            "theme_color": "#101218",
            "icons": [
                {"src": "/icon.svg", "sizes": "any", "type": "image/svg+xml", "purpose": "any maskable"}
            ],
        },
        media_type="application/manifest+json",
    )
