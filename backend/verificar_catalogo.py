"""Verifica datos/catalogo_clasicos.json contra Open Library y escribe docs/verificacion-catalogo.md.

    python verificar_catalogo.py

Sale a internet (las pruebas nunca lo hacen) y tarda unos 15 minutos: va despacio a propósito,
porque la Covers API solo permite 100 consultas por ISBN cada 5 minutos.

Por cada libro revisa:
  1. que el ISBN exista en Open Library (https://openlibrary.org/isbn/<isbn>.json),
  2. que sea la edición anotada en el archivo, esté en español y su título coincida con el nuestro,
  3. si la Covers API tiene portada para ese ISBN.
"""
import json
import re
import time
import unicodedata
from datetime import date
from pathlib import Path

import requests

RAIZ_BACKEND = Path(__file__).resolve().parent
ARCHIVO = RAIZ_BACKEND / "datos" / "catalogo_clasicos.json"
REPORTE = RAIZ_BACKEND.parent / "docs" / "verificacion-catalogo.md"
AGENTE = "BibliotecaInadaptados/1.0 (proyecto escolar)"
PAUSA_API = 1.1
PAUSA_PORTADAS = 3.1
PALABRAS_VACIAS = {"el", "la", "los", "las", "de", "del", "y", "e", "en", "un", "una", "a", "o", "al"}


def fichas(texto: str) -> set[str]:
    texto = unicodedata.normalize("NFKD", texto or "")
    texto = "".join(c for c in texto if not unicodedata.combining(c)).lower()
    return {f for f in re.sub(r"[^a-z0-9ñ]+", " ", texto).split() if f not in PALABRAS_VACIAS}


def pedir(url: str, metodo: str = "GET") -> requests.Response | None:
    for intento in range(3):
        try:
            respuesta = requests.request(metodo, url, headers={"User-Agent": AGENTE}, timeout=30,
                                         allow_redirects=(metodo == "GET"))
        except requests.RequestException:
            time.sleep(5 * (intento + 1))
            continue
        if respuesta.status_code in (429, 500, 502, 503, 504):
            time.sleep(15 * (intento + 1))
            continue
        return respuesta
    return None


def verificar(libro: dict) -> tuple[str, str]:
    """(estado de la edición, estado de la portada)."""
    respuesta = pedir(f"https://openlibrary.org/isbn/{libro['isbn']}.json")
    time.sleep(PAUSA_API)
    if respuesta is None:
        edicion = "no se pudo consultar"
    elif respuesta.status_code == 404:
        edicion = "ISBN no encontrado"
    else:
        datos = respuesta.json()
        idiomas = [i.get("key") for i in datos.get("languages", [])]
        # Coincide si casi todo nuestro título está en el de la edición, o al revés
        # ("Percy Jackson y el ladrón del rayo" ↔ "El ladrón del rayo").
        nuestras, suyas = fichas(libro["nombre"]), fichas(datos.get("title", ""))
        comunes = len(nuestras & suyas)
        coincide = comunes >= 0.75 * len(nuestras) or (suyas and comunes >= 0.75 * len(suyas))
        if datos.get("key") != libro["edicion_open_library"]:
            edicion = f"el ISBN lleva a otra edición ({datos.get('key')})"
        elif "/languages/spa" not in idiomas:
            edicion = "la edición no está marcada en español"
        elif not coincide:
            edicion = f"el título no coincide («{datos.get('title')}»)"
        else:
            edicion = "verificada"

    portada = pedir(f"https://covers.openlibrary.org/b/isbn/{libro['isbn']}-M.jpg?default=false", "HEAD")
    time.sleep(PAUSA_PORTADAS)
    if portada is None:
        estado_portada = "no se pudo consultar"
    elif portada.status_code == 404:
        estado_portada = "no"
    elif portada.status_code in (200, 301, 302, 303, 307):
        estado_portada = "sí"
    else:
        estado_portada = f"HTTP {portada.status_code}"
    return edicion, estado_portada


def main() -> None:
    libros = json.loads(ARCHIVO.read_text(encoding="utf-8"))["libros"]
    filas = []
    for numero, libro in enumerate(libros, 1):
        edicion, portada = verificar(libro)
        filas.append((libro, edicion, portada))
        print(f"{numero:3}/{len(libros)}  {edicion:12}  portada: {portada:4}  {libro['nombre']}", flush=True)

    verificados = sum(edicion == "verificada" for _, edicion, _ in filas)
    con_portada = sum(portada == "sí" for _, _, portada in filas)
    lineas = [
        "# Verificación del catálogo de clásicos",
        "",
        f"Generado por `backend/verificar_catalogo.py` el {date.today().isoformat()} contra Open Library.",
        "",
        f"- Libros en `backend/datos/catalogo_clasicos.json`: **{len(filas)}**",
        f"- Edición verificada (el ISBN existe, es la edición anotada, está en español y el título coincide): "
        f"**{verificados}**",
        f"- Con portada en la Covers API: **{con_portada}** (los demás muestran el marcador de posición)",
        "",
        "Las categorías y los niveles de lectura no vienen de Open Library: los asignamos nosotros.",
        "",
        "| # | Libro | Autor | ISBN | Edición en Open Library | Verificación | Portada |",
        "|---|---|---|---|---|---|---|",
    ]
    for numero, (libro, edicion, portada) in enumerate(filas, 1):
        enlace = f"[{libro['edicion_open_library'].split('/')[-1]}](https://openlibrary.org{libro['edicion_open_library']})"
        lineas.append(f"| {numero} | {libro['nombre']} | {libro['autor']} | {libro['isbn']} | {enlace} | "
                      f"{edicion} | {portada} |")
    REPORTE.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print(f"\n{verificados} de {len(filas)} verificados, {con_portada} con portada. Reporte: {REPORTE}")


if __name__ == "__main__":
    main()
