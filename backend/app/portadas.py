"""Portadas de los libros desde la Covers API de Open Library, guardadas en una caché en disco.

Cada portada se descarga una sola vez: después se sirve desde backend/cache_portadas/. Si Open Library
no tiene portada para un ISBN, se anota un marcador para no volver a preguntar en un tiempo. Un error
de red no se anota: la próxima vez se vuelve a intentar.
"""
import re
import time
from pathlib import Path

import requests

from app.excepciones import ErrorAlDescargarPortada

URL_PORTADA = "https://covers.openlibrary.org/b/isbn/{isbn}-{tamano}.jpg?default=false"
CARPETA_CACHE = Path(__file__).resolve().parents[1] / "cache_portadas"
SEGUNDOS_LIMITE = 10
# Si Open Library no tenía portada, se vuelve a preguntar después de una semana.
SEGUNDOS_SIN_PORTADA = 7 * 24 * 60 * 60
AGENTE = "BibliotecaInadaptados/1.0 (proyecto escolar)"


def normalizar_isbn(isbn: str) -> str:
    return isbn.replace("-", "").replace(" ", "").upper()


def es_isbn(isbn: str) -> bool:
    """True si tiene forma de ISBN-10 o ISBN-13 (solo la forma; el dígito de control no se revisa aquí)."""
    return re.fullmatch(r"\d{13}|\d{9}[\dX]", isbn) is not None


def isbn_a_13(isbn: str) -> str:
    """Pasa un ISBN-10 a su ISBN-13 (978 + los 9 primeros dígitos + un dígito de control nuevo).

    Es el mismo libro escrito en el formato actual. Cualquier otra cosa se devuelve tal cual.
    """
    if re.fullmatch(r"\d{9}[\dX]", isbn) is None:
        return isbn
    base = "978" + isbn[:9]
    suma = sum(int(digito) * (1 if posicion % 2 == 0 else 3) for posicion, digito in enumerate(base))
    return base + str((10 - suma % 10) % 10)


def descargar_portada(isbn: str, destino: Path, tamano: str = "M") -> Path | None:
    """Descarga la portada a `destino`. Devuelve None si Open Library no tiene portada para ese ISBN.

    Lanza requests.RequestException si la red falla o Open Library responde con otro error.
    """
    isbn = normalizar_isbn(isbn)
    url = URL_PORTADA.format(isbn=isbn, tamano=tamano)

    respuesta = requests.get(url, timeout=SEGUNDOS_LIMITE, headers={"User-Agent": AGENTE})
    if respuesta.status_code == 404:
        return None  # Open Library no tiene portada para ese ISBN

    respuesta.raise_for_status()
    if not respuesta.headers.get("content-type", "").startswith("image/") or not respuesta.content:
        return None
    # Se escribe en un temporal y luego se renombra: así nunca queda en la caché una imagen a medias.
    temporal = destino.with_suffix(".parcial")
    temporal.write_bytes(respuesta.content)
    temporal.replace(destino)
    return destino


def obtener_portada(isbn: str) -> Path | None:
    """La ruta de la portada en la caché, descargándola si hace falta. None si no hay portada.

    Lanza ErrorAlDescargarPortada si Open Library no responde.
    """
    isbn = normalizar_isbn(isbn)
    CARPETA_CACHE.mkdir(exist_ok=True)
    imagen = CARPETA_CACHE / f"{isbn}.jpg"
    sin_portada = CARPETA_CACHE / f"{isbn}.sin-portada"

    if imagen.exists():
        return imagen
    if sin_portada.exists() and time.time() - sin_portada.stat().st_mtime < SEGUNDOS_SIN_PORTADA:
        return None

    try:
        ruta = descargar_portada(isbn, imagen)
    except requests.RequestException as error:
        raise ErrorAlDescargarPortada(isbn) from error
    if ruta is None:
        sin_portada.touch()
    return ruta
