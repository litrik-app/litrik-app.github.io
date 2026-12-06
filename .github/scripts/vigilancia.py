"""Vigilancia de config/precios.json (web de Litrik).

  python3 .github/scripts/vigilancia.py validar   -> comprueba el formato (falla si hay algo mal)
  python3 .github/scripts/vigilancia.py vigilar   -> prueba cada direccion y abre/cierra la incidencia

Las reglas de validar son las mismas que aplica la app (MinisterioEndpoints.isAllowed).
Solo usa la biblioteca estandar de Python.
"""
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

FICHERO = "config/precios.json"
MAX_BYTES = 16 * 1024
CONSULTA = "EstacionesTerrestres/FiltroProvinciaProducto/28/1"  # Madrid, gasolina 95: unos cientos de KB
TIEMPO_MAX = 60
TITULO = "El servicio de precios del Ministerio no responde"
ETIQUETA = "vigilancia-precios"
AVISAR_A = "Alexitu24"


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


def probar(base):
    """None si responde 200 con ResultadoConsulta OK; si no, el motivo."""
    req = urllib.request.Request(base + CONSULTA, headers={
        "Accept": "application/json",
        "User-Agent": "litrik-vigilancia (GitHub Actions)",
    })
    try:
        with urllib.request.urlopen(req, timeout=TIEMPO_MAX) as r:
            codigo = r.status
            cuerpo = r.read()
    except urllib.error.HTTPError as e:
        return f"HTTP {e.code}"
    except Exception as e:  # tiempo agotado, DNS, SSL, conexion...
        return f"{type(e).__name__}: {e}"
    if codigo != 200:
        return f"HTTP {codigo}"
    try:
        doc = json.loads(cuerpo.decode("utf-8-sig"))
    except Exception:
        return "HTTP 200 pero la respuesta no es JSON"
    resultado = doc.get("ResultadoConsulta") if isinstance(doc, dict) else None
    if resultado != "OK":
        return f"HTTP 200 pero ResultadoConsulta = {resultado!r}"
    return None


def api(metodo, ruta, cuerpo=None):
    url = f"https://api.github.com/repos/{os.environ['GITHUB_REPOSITORY']}{ruta}"
    datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
    req = urllib.request.Request(url, data=datos, method=metodo, headers={
        "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "Content-Type": "application/json",
    })
    with urllib.request.urlopen(req, timeout=30) as r:
        texto = r.read()
        return json.loads(texto) if texto else None


def vigilar():
    validas, errores = leer_y_validar()
    if not validas:
        print("::error::No hay ninguna direccion valida en el fichero; lo avisa el paso de validar.")
        return 1
    if os.environ.get("SIMULAR_FALLO") == "true":  # lanzamiento manual, para probar que llega el email
        resultados = {u: "fallo simulado (lanzamiento manual de prueba)" for u in validas}
    else:
        resultados = {u: probar(u) for u in validas}
    for u, fallo in resultados.items():
        print(f"{'OK   ' if fallo is None else 'FALLA'} {u}" + (f"  ->  {fallo}" if fallo else ""))
    alguna_ok = any(f is None for f in resultados.values())

    abiertas = api("GET", f"/issues?state=open&labels={ETIQUETA}&per_page=10") or []
    abiertas = [i for i in abiertas if "pull_request" not in i]
    ejecucion = (f"{os.environ.get('GITHUB_SERVER_URL', 'https://github.com')}/"
                 f"{os.environ['GITHUB_REPOSITORY']}/actions/runs/{os.environ.get('GITHUB_RUN_ID', '')}")
    detalle = "\n".join(f"- `{u}` → {'responde bien' if f is None else f}" for u, f in resultados.items())

    if alguna_ok:
        for issue in abiertas:
            api("POST", f"/issues/{issue['number']}/comments", {
                "body": f"Vuelve a funcionar:\n\n{detalle}\n\n[Comprobación]({ejecucion}). Se cierra sola."})
            api("PATCH", f"/issues/{issue['number']}", {"state": "closed", "state_reason": "completed"})
            print(f"Incidencia #{issue['number']} cerrada.")
        return 0

    if abiertas:
        print(f"Siguen fallando todas; la incidencia #{abiertas[0]['number']} ya esta abierta.")
        return 0
    cuerpo = (
        f"@{AVISAR_A} Fallan **todas** las direcciones de `config/precios.json` con la consulta "
        f"`{CONSULTA}`:\n\n{detalle}\n\n"
        "La app sigue enseñando los últimos precios guardados, pero no puede actualizarlos.\n\n"
        "Qué hacer: guía «Qué hacer si el Ministerio cambia la dirección» "
        "(`play-store/guia-cambio-direccion-ministerio.md` en el repositorio de la app) y "
        f"[config/README.md](https://github.com/{os.environ['GITHUB_REPOSITORY']}/blob/main/config/README.md).\n\n"
        f"[Comprobación]({ejecucion}). Esta incidencia se cierra sola cuando alguna dirección vuelva a responder."
    )
    try:  # la etiqueta, por si aun no existe
        api("POST", "/labels", {"name": ETIQUETA, "color": "d93f0b",
                                "description": "Fallo del servicio de precios (vigilancia automatica)"})
    except urllib.error.HTTPError as e:
        if e.code != 422:  # 422 = ya existe
            raise
    nueva = api("POST", "/issues", {"title": TITULO, "body": cuerpo, "labels": [ETIQUETA], "assignees": [AVISAR_A]})
    print(f"Abierta la incidencia #{nueva['number']}.")
    return 0


if __name__ == "__main__":
    modo = sys.argv[1] if len(sys.argv) > 1 else ""
    if modo == "validar":
        sys.exit(validar())
    if modo == "vigilar":
        sys.exit(vigilar())
    print(__doc__)
    sys.exit(2)
