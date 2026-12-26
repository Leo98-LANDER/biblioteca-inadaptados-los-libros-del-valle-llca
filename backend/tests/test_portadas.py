"""Portadas: ninguna prueba sale a internet. Open Library se reemplaza por respuestas falsas."""
import pytest
import requests

from app import portadas
from app.modelos import Libro

JPEG_FALSO = b"\xff\xd8\xff\xe0una imagen de prueba"
ISBN_FUERA_DEL_CATALOGO = "9780000000002"


class RespuestaFalsa:
    def __init__(self, codigo, contenido=b"", tipo="image/jpeg"):
        self.status_code = codigo
        self.content = contenido
        self.headers = {"content-type": tipo}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")


@pytest.fixture
def open_library_falso(monkeypatch):
    """open_library_falso(respuesta o excepción) pone un requests.get falso y devuelve las URL pedidas."""
    pedidas = []

    def poner(resultado):
        def get_falso(url, **kwargs):
            pedidas.append(url)
            if isinstance(resultado, Exception):
                raise resultado
            return resultado

        monkeypatch.setattr(portadas.requests, "get", get_falso)
        return pedidas

    return poner


@pytest.fixture
def isbn_del_catalogo(sesion_de_prueba):
    return sesion_de_prueba.query(Libro).filter(Libro.isbn.is_not(None)).order_by(Libro.id).first().isbn


def test_portada_no_disponible_responde_404_y_no_vuelve_a_preguntar(cliente, open_library_falso, isbn_del_catalogo):
    pedidas = open_library_falso(RespuestaFalsa(404))

    primera = cliente.get(f"/portadas/{isbn_del_catalogo}")
    segunda = cliente.get(f"/portadas/{isbn_del_catalogo}")

    assert primera.status_code == 404
    assert primera.json() == {"detail": "Open Library no tiene portada para este libro"}
    assert segunda.status_code == 404
    assert pedidas == [f"https://covers.openlibrary.org/b/isbn/{isbn_del_catalogo}-M.jpg?default=false"]


def test_portada_disponible_se_descarga_una_vez_y_luego_sale_de_la_cache(
    cliente, open_library_falso, isbn_del_catalogo
):
    pedidas = open_library_falso(RespuestaFalsa(200, JPEG_FALSO))

    primera = cliente.get(f"/portadas/{isbn_del_catalogo}")
    segunda = cliente.get(f"/portadas/{isbn_del_catalogo}")

    assert primera.status_code == 200
    assert primera.headers["content-type"] == "image/jpeg"
    assert primera.content == JPEG_FALSO
    assert segunda.content == JPEG_FALSO
    assert len(pedidas) == 1


@pytest.mark.parametrize("falla", [requests.ConnectionError("sin red"), requests.Timeout("tardó demasiado")])
def test_portada_con_error_de_red_responde_502_y_se_reintenta_despues(
    cliente, open_library_falso, isbn_del_catalogo, falla
):
    open_library_falso(falla)
    con_falla = cliente.get(f"/portadas/{isbn_del_catalogo}")

    assert con_falla.status_code == 502
    assert con_falla.json() == {"detail": "No se pudo descargar la portada de Open Library. Inténtalo más tarde."}

    # El error de red no se guarda como "sin portada": cuando vuelve la red, la portada llega.
    open_library_falso(RespuestaFalsa(200, JPEG_FALSO))
    assert cliente.get(f"/portadas/{isbn_del_catalogo}").status_code == 200


def test_portada_cuando_open_library_responde_500_responde_502(cliente, open_library_falso, isbn_del_catalogo):
    open_library_falso(RespuestaFalsa(500, tipo="text/html"))

    assert cliente.get(f"/portadas/{isbn_del_catalogo}").status_code == 502


@pytest.mark.parametrize("isbn", [ISBN_FUERA_DEL_CATALOGO, "no-es-un-isbn"])
def test_portada_de_un_isbn_que_no_esta_en_el_catalogo_responde_404_sin_salir_a_internet(
    cliente, open_library_falso, isbn
):
    pedidas = open_library_falso(RespuestaFalsa(200, JPEG_FALSO))

    respuesta = cliente.get(f"/portadas/{isbn}")

    assert respuesta.status_code == 404
    assert pedidas == []


@pytest.mark.parametrize("isbn_10, isbn_13", [
    ("8423307328", "9788423307326"), ("0856683442", "9780856683442"), ("848329136X", "9788483291368"),
])
def test_isbn_a_13_convierte_un_isbn_10_y_deja_igual_lo_demas(isbn_10, isbn_13):
    assert portadas.isbn_a_13(isbn_10) == isbn_13
    assert portadas.isbn_a_13(isbn_13) == isbn_13
    assert portadas.isbn_a_13("no-es-un-isbn") == "no-es-un-isbn"


def test_portada_pedida_con_el_isbn_10_encuentra_el_libro_por_su_isbn_13(
    cliente, open_library_falso, sesion_de_prueba
):
    libro = sesion_de_prueba.query(Libro).filter_by(nombre="La familia de Pascual Duarte").one()
    pedidas = open_library_falso(RespuestaFalsa(200, JPEG_FALSO))

    respuesta = cliente.get("/portadas/84-233-0732-8")

    assert libro.isbn == "9788423307326"
    assert respuesta.status_code == 200
    assert pedidas == [f"https://covers.openlibrary.org/b/isbn/{libro.isbn}-M.jpg?default=false"]
