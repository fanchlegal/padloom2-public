import httpx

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
    ],
    "outputs": ["success", "error"],
}


async def run(ctx, config, pl):
    method = config.get("method", "GET").upper()
    url = config.get("url", "")
    body = config.get("json_body")
    try:
        response = await pl.http.call(method, url, json=body)
    except httpx.HTTPError as exc:
        ctx["http_error"] = str(exc)
        return "error"
    ctx["http_status"] = response.status_code
    ctx["http_body"] = response.text
    return "success" if response.is_success else "error"
