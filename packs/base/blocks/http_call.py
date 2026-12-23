import json

import httpx

from blocks.values import resolve_dollar

BLOCK = {
    "kind": "http_call",
    "label": "Appel HTTP",
    "category": "Sortie",
    "fields": [
        {
            "key": "method",
            "label": "Méthode",
            "type": "select",
            "options": ["GET", "POST", "PUT", "DELETE"],
            "default": "GET",
        },
        {"key": "url", "label": "URL", "type": "text", "placeholder": "https://...", "default": ""},
        {
            # `text` et non `json` : un champ `json` garde en silence la dernière valeur valide quand
            # la saisie est mal écrite, et ne se vide pas.
            "key": "json_body",
            "label": "Contenu (JSON)",
            "type": "text",
            "multiline": True,
            "default": "",
            "hint": 'Vide : rien n\'est joint. Exemple : {"on": true}. "$v", guillemets compris, prend la '
            "valeur du geste (0 à 1). La plupart des appareils attendent un contenu avec PUT ou POST, "
            "pas GET.",
        },
    ],
    "outputs": ["success", "error"],
}


def _fill(value, ctx):
    """Remplace les "$clé" à toute profondeur. Un nom absent du contexte reste tel quel, au lieu du 0
    de `resolve_dollar` : un mot de passe qui commence par « $ » doit partir comme il est écrit."""
    if isinstance(value, dict):
        return {key: _fill(item, ctx) for key, item in value.items()}
    if isinstance(value, list):
        return [_fill(item, ctx) for item in value]
    return resolve_dollar(value, ctx) if isinstance(value, str) and value[1:] in ctx else value


async def run(ctx, config, pl):
    method = config.get("method", "GET").upper()
    url = config.get("url", "")
    body = config.get("json_body")
    if isinstance(body, str):  # saisi dans le champ ; par l'API ou un import, c'est déjà un objet
        try:
            body = json.loads(body) if body.strip() else None
        except json.JSONDecodeError as exc:
            ctx["http_error"] = (
                f"Contenu JSON mal écrit, ligne {exc.lineno}, colonne {exc.colno} : rien n'a été envoyé"
            )
            return "error"
    try:
        response = await pl.http.call(method, url, json=_fill(body, ctx))
    except (httpx.HTTPError, TypeError, ValueError) as exc:  # les deux derniers : NaN, valeur non JSON
        ctx["http_error"] = str(exc)
        return "error"
    ctx["http_status"] = response.status_code
    ctx["http_body"] = response.text
    return "success" if response.is_success else "error"
