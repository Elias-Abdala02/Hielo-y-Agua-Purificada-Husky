# core/utils.py
def detectar_url(texto: str) -> str | None:
    if not texto: return None
    for token in texto.split():
        t = token.strip()
        if t.lower().startswith(("http://", "https://")):
            return t
    return None
