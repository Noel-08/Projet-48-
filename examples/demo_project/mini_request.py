"""Mini-bibliothèque de parsing d'en-têtes HTTP (projet de démonstration).

Contient volontairement un bug : parse_headers() plante quand la liste
d'en-têtes est None (requête sans en-têtes).
"""


def parse_headers(raw_headers):
    """Transforme une liste de lignes 'Clé: Valeur' en dict."""
    headers = {}
    for line in raw_headers:
        key, _, value = line.partition(":")
        headers[key.strip()] = value.strip()
    return headers


def content_length(raw_headers):
    """Retourne la valeur de Content-Length, 0 si absent."""
    headers = parse_headers(raw_headers)
    return int(headers.get("Content-Length", 0))
