"""Turns what people type as a Dolibarr address into the API's base address."""

API = "/api/index.php"


def api_url(typed: str) -> str:
    """'localhost:8081' or a pasted page address -> the API's base address."""
    url = typed.strip().rstrip("/")
    if "://" not in url:
        url = "http://" + url
    url = url.removesuffix("/index.php") if not url.endswith(API) else url
    return url if url.endswith(API) else url + API
