"""Comprobacion de config/precios.json (web de Litrik).

  python3 .github/scripts/vigilancia.py validar   -> comprueba el formato (falla si hay algo mal)

Las reglas son las mismas que aplica la app (MinisterioEndpoints.isAllowed).
Solo usa la biblioteca estandar de Python.

1.0.10 (20-12-2026): quitada la prueba horaria de las direcciones ("vigilar"): los servidores de
GitHub no llegan al Ministerio. El aviso de caidas lo da la app (Crashlytics).
"""
import json
import sys
import urllib.parse

FICHERO = "config/precios.json"
MAX_BYTES = 16 * 1024


def error_de_direccion(url):
    """None si la direccion es valida para la app; si no, el motivo."""
    if not isinstance(url, str):
        return "no es un texto"
    url = url.strip()
    try:
        p = urllib.parse.urlsplit(url)
        port = p.port
    except ValueError:
        return "no es una direccion valida"
    host = (p.hostname or "").lower()
    if p.scheme.lower() != "https":
        return "no empieza por https://"
    if not (host == "gob.es" or host.endswith(".gob.es")):
        return "no es de un dominio gob.es"
    if p.username is not None or p.password is not None:
        return "lleva usuario o contrasena"
    if port not in (None, 443):
        return "lleva un puerto"
    if p.query or "?" in url:
        return "lleva ?parametros"
    if p.fragment or "#" in url:
        return "lleva #fragmento"
    return None


def leer_y_validar():
    """(direcciones validas normalizadas, lista de errores)."""
    errores = []
    try:
        with open(FICHERO, "rb") as f:
            datos = f.read()
    except OSError as e:
        return [], [f"No se puede leer {FICHERO}: {e}"]
    if len(datos) > MAX_BYTES:
        errores.append(f"Ocupa {len(datos)} bytes; la app no acepta mas de {MAX_BYTES}.")
    try:
        doc = json.loads(datos.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        return [], errores + [f"No es JSON valido: {e} (revisa comillas y comas)."]
    if not isinstance(doc, dict):
        return [], errores + ["Debe ser un objeto { ... }."]
    if doc.get("version") != 1 or isinstance(doc.get("version"), bool):
        errores.append('"version" debe ser 1.')
    lista = doc.get("ministerio_precios")
    if not isinstance(lista, list) or not lista:
        return [], errores + ['"ministerio_precios" debe ser una lista con al menos una direccion.']
    validas = []
    for i, url in enumerate(lista, 1):
        motivo = error_de_direccion(url)
        if motivo:
            errores.append(f"Direccion {i} ({url!r}): {motivo}. La app la ignoraria.")
            continue
        url = url.strip()
        if not url.endswith("/"):
            url += "/"
        if url in validas:
            errores.append(f"Direccion {i} repetida: {url}")
            continue
        validas.append(url)
    return validas, errores


def validar():
    validas, errores = leer_y_validar()
    for e in errores:
        print(f"::error file={FICHERO}::{e}")
    if errores:
        return 1
    print(f"{FICHERO} correcto: {len(validas)} direcciones.")
    for u in validas:
        print(f"  {u}")
    return 0


if __name__ == "__main__":
    modo = sys.argv[1] if len(sys.argv) > 1 else ""
    if modo == "validar":
        sys.exit(validar())
    print(__doc__)
    sys.exit(2)
