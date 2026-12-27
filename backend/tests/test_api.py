import math

import pytest

from app import api
from app.catalogo import Catalogo
from app.esquemas import MAXIMO_SKIP
from app.modelos import Autor, Bibliotecario, Libro
from app.seguridad import HASH_PARA_CORREOS_QUE_NO_EXISTEN, hashear, verificar_contrasena

LIBRO_VALIDO = {"nombre": "Balún Canán", "autor_id": 1, "editorial_id": 1}


def test_la_contrasena_correcta_verifica_y_la_incorrecta_no():
    hash_guardado = hashear("una-contrasena-de-prueba")

    assert verificar_contrasena("una-contrasena-de-prueba", hash_guardado)
    assert not verificar_contrasena("otra-contrasena", hash_guardado)


def test_login_con_correo_y_contrasena_correctos_responde_200_con_token(cliente, credenciales_de_ximena):
    respuesta = cliente.post("/login", data=credenciales_de_ximena)

    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert cuerpo["access_token"]
    assert cuerpo["token_type"] == "bearer"


def test_login_con_contrasena_incorrecta_responde_401(cliente, credenciales_de_ximena):
    credenciales_de_ximena["password"] = "no-es-la-contrasena"

    respuesta = cliente.post("/login", data=credenciales_de_ximena)

    assert respuesta.status_code == 401


def test_crear_libro_con_token_responde_201(cliente, encabezado_con_token):
    respuesta = cliente.post("/libros", json=LIBRO_VALIDO, headers=encabezado_con_token)

    assert respuesta.status_code == 201
    assert respuesta.json()["nombre"] == LIBRO_VALIDO["nombre"]


def test_crear_libro_sin_token_responde_401(cliente):
    respuesta = cliente.post("/libros", json=LIBRO_VALIDO)

    assert respuesta.status_code == 401


@pytest.fixture
def libro_nuevo(cliente, encabezado_con_token, sesion_de_prueba):
    """Un libro dado de alta en la prueba (nadie más lo tiene ni lo ha pedido): su id."""
    datos = {**LIBRO_VALIDO, "nombre": "Libro de prueba para dar de baja"}
    respuesta = cliente.post("/libros", json=datos, headers=encabezado_con_token)
    assert respuesta.status_code == 201, respuesta.text
    # El id de la respuesta es el que quedó en la base (dentro de la misma transacción).
    assert respuesta.json()["id"] == sesion_de_prueba.query(Libro).filter_by(nombre=datos["nombre"]).one().id
    return respuesta.json()["id"]


def test_crear_libro_devuelve_su_id_y_lo_que_se_mando(cliente, encabezado_con_token, sesion_de_prueba):
    respuesta = cliente.post("/libros", json=LIBRO_VALIDO, headers=encabezado_con_token)

    assert respuesta.status_code == 201
    cuerpo = respuesta.json()
    assert cuerpo == {**LIBRO_VALIDO, "id": cuerpo["id"]}
    assert sesion_de_prueba.get(Libro, cuerpo["id"]).nombre == LIBRO_VALIDO["nombre"]
    assert cliente.get(f"/libros/{cuerpo['id']}").json()["nombre"] == LIBRO_VALIDO["nombre"]


def test_actualizar_libro_devuelve_su_id_y_los_datos_nuevos(cliente, encabezado_con_token, libro_nuevo):
    cambios = {**LIBRO_VALIDO, "nombre": "Libro de prueba con otro nombre"}

    respuesta = cliente.put(f"/libros/{libro_nuevo}", json=cambios, headers=encabezado_con_token)

    assert respuesta.status_code == 200
    assert respuesta.json() == {**cambios, "id": libro_nuevo}
    assert cliente.get(f"/libros/{libro_nuevo}").json()["nombre"] == cambios["nombre"]


def test_login_con_correo_que_no_existe_verifica_igual_contra_el_hash_fijo(cliente, monkeypatch):
    """Para que tarde lo mismo que con un correo que sí existe: también pasa por bcrypt."""
    verificados = []

    def verificar_y_anotar(contrasena, hash_guardado):
        verificados.append(hash_guardado)
        return verificar_contrasena(contrasena, hash_guardado)

    monkeypatch.setattr(api, "verificar_contrasena", verificar_y_anotar)

    respuesta = cliente.post("/login", data={"username": "nadie@ejemplo.com", "password": "lo-que-sea"})

    assert respuesta.status_code == 401
    assert respuesta.json() == {"detail": "Correo o contraseña incorrectos"}  # el mismo mensaje que con otra contraseña
    assert verificados == [HASH_PARA_CORREOS_QUE_NO_EXISTEN]


def test_el_hash_fijo_cuesta_lo_mismo_que_el_de_la_bibliotecaria(sesion_de_prueba, credenciales_de_ximena):
    ximena = sesion_de_prueba.query(Bibliotecario).filter_by(correo=credenciales_de_ximena["username"]).one()

    # "$2b$12$": algoritmo y costo de bcrypt. Con el mismo costo, verificar tarda lo mismo.
    assert HASH_PARA_CORREOS_QUE_NO_EXISTEN[:7] == ximena.contrasena_hash[:7]
    assert not verificar_contrasena(credenciales_de_ximena["password"], HASH_PARA_CORREOS_QUE_NO_EXISTEN)


@pytest.mark.parametrize("parametros, campo", [
    ({"limit": 0}, "limit"),
    ({"limit": 101}, "limit"),
    ({"skip": -1}, "skip"),
], ids=["limit-0", "limit-101", "skip-menos-1"])
def test_libros_con_limit_o_skip_fuera_de_rango_responde_422(cliente, parametros, campo):
    respuesta = cliente.get("/libros", params=parametros)

    assert respuesta.status_code == 422
    assert [error["loc"] for error in respuesta.json()["detail"]] == [["query", campo]]


def prestar_y_devolver(cliente, encabezado, libro_id, veces):
    """Presta el libro `veces` veces a un lector nuevo y lo devuelve cada vez: deja `veces` préstamos en su historial."""
    lector = {"nombre": "Lector de prueba", "edad": 16, "direccion": "Calle Inventada 1", "grado": None}
    lector_id = cliente.post("/lectores", json=lector, headers=encabezado).json()["id"]
    for _ in range(veces):
        prestamo = cliente.post("/prestamos", json={"lector_id": lector_id, "libro_id": libro_id}, headers=encabezado)
        assert prestamo.status_code == 201, prestamo.text
        devolucion = cliente.post(f"/prestamos/{prestamo.json()['id']}/devolucion", headers=encabezado)
        assert devolucion.status_code == 200, devolucion.text


def test_borrar_un_libro_sin_prestamos_con_token_responde_204_y_ya_no_existe(cliente, encabezado_con_token, libro_nuevo):
    respuesta = cliente.delete(f"/libros/{libro_nuevo}", headers=encabezado_con_token)

    assert respuesta.status_code == 204
    assert cliente.get(f"/libros/{libro_nuevo}").status_code == 404


def test_borrar_un_libro_sin_token_responde_401_y_no_lo_borra(cliente, libro_nuevo):
    respuesta = cliente.delete(f"/libros/{libro_nuevo}")

    assert respuesta.status_code == 401
    assert cliente.get(f"/libros/{libro_nuevo}").status_code == 200


def test_borrar_el_libro_999999_que_no_existe_responde_404(cliente, encabezado_con_token):
    respuesta = cliente.delete("/libros/999999", headers=encabezado_con_token)

    assert respuesta.status_code == 404


@pytest.mark.parametrize(("veces", "mensaje"), [(1, "tiene 1 préstamo"), (2, "tiene 2 préstamos")])
def test_borrar_un_libro_con_prestamos_devueltos_responde_409_en_singular_o_plural(
    cliente, encabezado_con_token, libro_nuevo, veces, mensaje
):
    prestar_y_devolver(cliente, encabezado_con_token, libro_nuevo, veces)

    respuesta = cliente.delete(f"/libros/{libro_nuevo}", headers=encabezado_con_token)

    assert respuesta.status_code == 409
    assert respuesta.json() == {"detail": f"El libro {libro_nuevo} {mensaje}"}
    assert cliente.get(f"/libros/{libro_nuevo}").status_code == 200


def test_pedir_el_libro_999999_que_no_existe_responde_404(cliente):
    respuesta = cliente.get("/libros/999999")

    assert respuesta.status_code == 404


def test_crear_libro_con_nombre_vacio_y_con_token_responde_422(cliente, encabezado_con_token):
    respuesta = cliente.post("/libros", json={**LIBRO_VALIDO, "nombre": ""}, headers=encabezado_con_token)

    assert respuesta.status_code == 422


def test_la_tanda_skip_0_limit_2_trae_exactamente_2_libros(cliente):
    respuesta = cliente.get("/libros", params={"skip": 0, "limit": 2})

    assert respuesta.status_code == 200
    assert len(respuesta.json()) == 2


def test_saltar_todos_los_libros_trae_lista_vacia_con_200(cliente, sesion_de_prueba):
    # Antes saltaba 50, cuando había 3 libros; con el catálogo de ~200 se salta el total.
    respuesta = cliente.get("/libros", params={"skip": Catalogo(sesion_de_prueba).total_libros()})

    assert respuesta.status_code == 200
    assert respuesta.json() == []


def test_get_autores_sin_token_responde_200_con_id_y_nombre_ordenados_por_id(cliente):
    respuesta = cliente.get("/autores")

    assert respuesta.status_code == 200
    autores = respuesta.json()
    assert all(set(autor) == {"id", "nombre"} for autor in autores)
    ids = [autor["id"] for autor in autores]
    assert ids == sorted(ids) and len(ids) == len(set(ids))
    assert {"Juan Rulfo", "Elena Garro"} <= {autor["nombre"] for autor in autores}


def test_get_editoriales_sin_token_responde_200_con_id_y_nombre_ordenados_por_id(cliente):
    respuesta = cliente.get("/editoriales")

    assert respuesta.status_code == 200
    editoriales = respuesta.json()
    assert all(set(editorial) == {"id", "nombre"} for editorial in editoriales)
    ids = [editorial["id"] for editorial in editoriales]
    assert ids == sorted(ids) and len(ids) == len(set(ids))
    assert {"Fondo de Cultura Económica", "Joaquín Mortiz"} <= {editorial["nombre"] for editorial in editoriales}


def test_get_libros_dice_el_total_en_el_encabezado_con_y_sin_filtro(cliente, sesion_de_prueba):
    total = Catalogo(sesion_de_prueba).total_libros()
    rulfo = sesion_de_prueba.query(Autor).filter_by(nombre="Juan Rulfo").one()
    libros_de_rulfo = sesion_de_prueba.query(Libro).filter_by(autor_id=rulfo.id).count()

    todos = cliente.get("/libros", params={"skip": 0, "limit": 10})
    de_rulfo = cliente.get("/libros", params={"autor_id": rulfo.id})

    assert todos.headers["X-Total-Libros"] == str(total)
    assert len(todos.json()) == 10  # el total no cambia cuántos libros trae la página
    assert de_rulfo.headers["X-Total-Libros"] == str(libros_de_rulfo)


def test_la_ultima_pagina_segun_el_total_trae_libros_y_la_siguiente_ya_no(cliente, sesion_de_prueba):
    # En la página ceil(total / 10) el sitio cambia "Siguiente" por "Volver al inicio": esa página no puede
    # quedar vacía y nunca se pide la que sigue. Con un autor de pocos libros hay una sola página.
    total = int(cliente.get("/libros").headers["X-Total-Libros"])
    ultima_pagina = math.ceil(total / 10)
    rulfo = sesion_de_prueba.query(Autor).filter_by(nombre="Juan Rulfo").one()

    ultima = cliente.get("/libros", params={"skip": (ultima_pagina - 1) * 10, "limit": 10})
    despues = cliente.get("/libros", params={"skip": ultima_pagina * 10, "limit": 10})
    de_rulfo = cliente.get("/libros", params={"autor_id": rulfo.id, "skip": 0, "limit": 10})

    assert 1 <= len(ultima.json()) <= 10
    assert despues.json() == []
    assert math.ceil(int(de_rulfo.headers["X-Total-Libros"]) / 10) == 1
    assert len(de_rulfo.json()) == int(de_rulfo.headers["X-Total-Libros"])


def test_get_raiz_sirve_el_front_en_html_sin_token(cliente):
    respuesta = cliente.get("/")

    assert respuesta.status_code == 200
    assert respuesta.headers["content-type"].startswith("text/html")
    assert "Biblioteca Inadaptados" in respuesta.text
    assert cliente.get("/app.js").status_code == 200
    assert cliente.get("/estilos.css").status_code == 200


def test_el_front_se_sirve_con_cache_control_no_cache_y_se_revalida_con_304(cliente):
    for ruta in ["/", "/index.html", "/app.js", "/estilos.css"]:
        respuesta = cliente.get(ruta)
        sin_cambios = cliente.get(ruta, headers={"If-None-Match": respuesta.headers["etag"]})

        assert respuesta.status_code == 200, ruta
        assert respuesta.headers["cache-control"] == "no-cache", ruta
        assert sin_cambios.status_code == 304, ruta
        assert sin_cambios.headers["cache-control"] == "no-cache", ruta


def test_las_portadas_conservan_su_cache_de_una_semana(cliente, monkeypatch, sesion_de_prueba, tmp_path):
    # El no-cache es solo para el front: una portada no cambia y el navegador la guarda una semana.
    from app.api import obtener_buscador_de_portadas, app as la_app

    portada = tmp_path / "portada.jpg"
    portada.write_bytes(b"\xff\xd8\xff\xe0portada")
    isbn = sesion_de_prueba.query(Libro).filter(Libro.isbn.is_not(None)).first().isbn
    la_app.dependency_overrides[obtener_buscador_de_portadas] = lambda: (lambda _isbn: portada)
    try:
        respuesta = cliente.get(f"/portadas/{isbn}")
    finally:
        la_app.dependency_overrides.pop(obtener_buscador_de_portadas)

    assert respuesta.status_code == 200
    assert respuesta.headers["cache-control"] == "public, max-age=604800"


# ---------- Recomendador del mostrador (ninguna prueba llama a Gemini) ----------

import httpx2  # noqa: E402
from google.genai import errors as errores_de_gemini  # noqa: E402
from pydantic import SecretStr  # noqa: E402

from app import ia  # noqa: E402
from app.config import obtener_configuracion  # noqa: E402
from app.esquemas import RecomendacionIA  # noqa: E402
from app.excepciones import ErrorDelProveedorIA  # noqa: E402

GUSTO = {"gusto": "le gustó Pedro Páramo, quiere algo corto y mexicano"}


def usar_configuracion(monkeypatch, gemini_api_key):
    """Hace que ia.py vea una configuración con la key indicada (None = sin key)."""
    copia = obtener_configuracion().model_copy(update={"gemini_api_key": gemini_api_key})
    monkeypatch.setattr(ia, "obtener_configuracion", lambda: copia)


def cliente_de_gemini_que_lanza(error):
    class ClienteFalso:
        def __init__(self, *args, **kwargs):
            self.models = self

        def generate_content(self, **kwargs):
            raise error

    return ClienteFalso


def test_recomendaciones_sin_token_responde_401(cliente):
    respuesta = cliente.post("/recomendaciones", json=GUSTO)

    assert respuesta.status_code == 401


def test_recomendaciones_con_respuesta_falsa_responde_200_y_descarta_el_libro_inventado(
    cliente, encabezado_con_token, recomendador_falso, sesion_de_prueba
):
    libros = sesion_de_prueba.query(Libro).order_by(Libro.id).all()
    primero, segundo = libros[0], libros[1]

    def recomendar_falso(gusto, catalogo):
        assert gusto == GUSTO["gusto"]
        assert {"id", "nombre", "autor", "editorial"} == set(catalogo[0])
        return [
            RecomendacionIA(libro_id=primero.id, motivo="Es del mismo autor."),
            RecomendacionIA(libro_id=999999, motivo="Un libro que el modelo inventó."),
            RecomendacionIA(libro_id=primero.id, motivo="Repetido."),
            RecomendacionIA(libro_id=segundo.id, motivo="Es corto y mexicano."),
        ]

    recomendador_falso(recomendar_falso)
    respuesta = cliente.post("/recomendaciones", json=GUSTO, headers=encabezado_con_token)

    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert 999999 not in [r["libro_id"] for r in cuerpo]
    assert len(cuerpo) <= 3
    assert cuerpo == [
        {"libro_id": primero.id, "nombre": primero.nombre, "motivo": "Es del mismo autor."},
        {"libro_id": segundo.id, "nombre": segundo.nombre, "motivo": "Es corto y mexicano."},
    ]


def test_recomendaciones_cuando_el_proveedor_falla_responde_502_con_su_mensaje(
    cliente, encabezado_con_token, recomendador_falso
):
    def recomendar_que_falla(gusto, catalogo):
        raise ErrorDelProveedorIA(502, ia.MENSAJE_FALLA_PROVEEDOR)

    recomendador_falso(recomendar_que_falla)
    respuesta = cliente.post("/recomendaciones", json=GUSTO, headers=encabezado_con_token)

    assert respuesta.status_code == 502
    assert respuesta.json() == {"detail": "Gemini no pudo generar la recomendación. Inténtalo más tarde."}


def test_recomendaciones_sin_api_key_responde_503(cliente, encabezado_con_token, monkeypatch):
    # Usa el recomendar real; el cliente de Gemini está bloqueado (conftest), así que si
    # intentara llamarlo la prueba fallaría.
    usar_configuracion(monkeypatch, None)

    respuesta = cliente.post("/recomendaciones", json=GUSTO, headers=encabezado_con_token)

    assert respuesta.status_code == 503
    assert respuesta.json() == {"detail": "El recomendador no está configurado: falta GEMINI_API_KEY en backend/.env"}


def test_recomendaciones_con_gusto_de_solo_espacios_responde_422(cliente, encabezado_con_token, recomendador_falso):
    recomendador_falso(lambda gusto, catalogo: pytest.fail("no se debió llamar al recomendador"))

    respuesta = cliente.post("/recomendaciones", json={"gusto": "     "}, headers=encabezado_con_token)

    assert respuesta.status_code == 422


def test_recomendaciones_con_catalogo_vacio_responde_404_sin_llamar_al_recomendador(
    cliente, encabezado_con_token, recomendador_falso, sesion_de_prueba
):
    sesion_de_prueba.query(Libro).delete()  # se deshace al terminar la prueba
    recomendador_falso(lambda gusto, catalogo: pytest.fail("no se debió llamar al recomendador"))

    respuesta = cliente.post("/recomendaciones", json=GUSTO, headers=encabezado_con_token)

    assert respuesta.status_code == 404
    assert respuesta.json() == {"detail": "El catálogo está vacío: no hay libros que recomendar"}


def test_ia_convierte_el_tiempo_agotado_en_error_504(monkeypatch):
    usar_configuracion(monkeypatch, SecretStr("clave-falsa-de-prueba"))
    monkeypatch.setattr(ia.genai, "Client", cliente_de_gemini_que_lanza(httpx2.ReadTimeout("tardó")))

    with pytest.raises(ErrorDelProveedorIA) as error:
        ia.recomendar("algo corto", [{"id": 1, "nombre": "x", "autor": "y", "editorial": "z"}])

    assert error.value.codigo == 504


def test_ia_convierte_un_error_del_proveedor_en_error_502(monkeypatch):
    usar_configuracion(monkeypatch, SecretStr("clave-falsa-de-prueba"))
    falla = errores_de_gemini.ServerError(500, {"error": {"code": 500, "message": "falla", "status": "INTERNAL"}})
    monkeypatch.setattr(ia.genai, "Client", cliente_de_gemini_que_lanza(falla))

    with pytest.raises(ErrorDelProveedorIA) as error:
        ia.recomendar("algo corto", [{"id": 1, "nombre": "x", "autor": "y", "editorial": "z"}])

    assert error.value.codigo == 502


# ---------- Búsqueda por título (GET /libros?titulo=...) ----------

def nombres_de(respuesta) -> list[str]:
    return [libro["nombre"] for libro in respuesta.json()]


@pytest.fixture
def libros_para_buscar(sesion_de_prueba):
    """Tres libros con nombres que no están en el catálogo, dentro de la transacción de la prueba."""
    from app.modelos import Editorial

    rulfo = sesion_de_prueba.query(Autor).filter_by(nombre="Juan Rulfo").one()
    otra = Autor(nombre="Autora de la búsqueda de prueba")
    sesion_de_prueba.add(otra)
    sesion_de_prueba.flush()
    editorial_id = sesion_de_prueba.query(Editorial).order_by(Editorial.id).first().id
    sesion_de_prueba.add_all([
        Libro(nombre="Zzq Ñandú ÉLITE", autor_id=rulfo.id, editorial_id=editorial_id),
        Libro(nombre="zzq nandu elite, segunda parte", autor_id=otra.id, editorial_id=editorial_id),
        Libro(nombre="Zzq 100% real_prueba", autor_id=otra.id, editorial_id=editorial_id),
    ])
    sesion_de_prueba.flush()
    return {"rulfo": rulfo, "otra": otra}


@pytest.mark.parametrize("titulo", ["ñandú élite", "NANDU ELITE", "Nandú", "zzq ñ"])
def test_buscar_por_titulo_es_parcial_y_no_distingue_mayusculas_ni_acentos(cliente, libros_para_buscar, titulo):
    respuesta = cliente.get("/libros", params={"titulo": titulo})

    assert respuesta.status_code == 200
    assert nombres_de(respuesta) == ["Zzq Ñandú ÉLITE", "zzq nandu elite, segunda parte"]
    assert respuesta.headers["X-Total-Libros"] == "2"


def test_buscar_paramo_sin_acento_encuentra_pedro_paramo(cliente):
    assert "Pedro Páramo" in nombres_de(cliente.get("/libros", params={"titulo": "paramo", "limit": 100}))


def test_la_busqueda_se_combina_con_el_autor_y_el_total_cuenta_lo_filtrado(cliente, libros_para_buscar):
    de_rulfo = cliente.get("/libros", params={"titulo": "nandu", "autor_id": libros_para_buscar["rulfo"].id})
    recortada = cliente.get("/libros", params={"titulo": "nandu", "limit": 1})

    assert nombres_de(de_rulfo) == ["Zzq Ñandú ÉLITE"]
    assert de_rulfo.headers["X-Total-Libros"] == "1"
    # El total no depende del recorte: cuenta todos los que coinciden.
    assert len(recortada.json()) == 1
    assert recortada.headers["X-Total-Libros"] == "2"


@pytest.mark.parametrize("titulo, total", [
    ("100%", "1"),        # el % es una letra más
    ("zzq%real", "0"),    # si % fuera comodín, encontraría «Zzq 100% real_prueba»
    ("l_p", "1"),         # «real_prueba»
    ("1_0", "0"),         # si _ fuera comodín, encontraría «100»
])
def test_los_comodines_de_like_se_buscan_como_letras(cliente, libros_para_buscar, titulo, total):
    assert cliente.get("/libros", params={"titulo": titulo}).headers["X-Total-Libros"] == total


@pytest.mark.parametrize("titulo", ["", "   "])
def test_un_titulo_vacio_o_de_espacios_no_filtra(cliente, sesion_de_prueba, titulo):
    total = Catalogo(sesion_de_prueba).total_libros()

    assert cliente.get("/libros", params={"titulo": titulo}).headers["X-Total-Libros"] == str(total)


def test_un_titulo_de_mas_de_200_caracteres_responde_422(cliente):
    respuesta = cliente.get("/libros", params={"titulo": "x" * 201})

    assert respuesta.status_code == 422
    assert respuesta.json()["detail"][0]["loc"] == ["query", "titulo"]


# ---------- Entradas que antes respondían 500 ----------

CONTRASENA_DE_73_BYTES = "x" * 73
# 37 eñes son 37 caracteres, pero 74 bytes en UTF-8: bcrypt cuenta bytes.
CONTRASENA_DE_74_BYTES_CON_ENES = "ñ" * 37


@pytest.mark.parametrize("contrasena", [CONTRASENA_DE_73_BYTES, CONTRASENA_DE_74_BYTES_CON_ENES], ids=["73-bytes", "enes"])
@pytest.mark.parametrize("correo_existe", [True, False], ids=["correo-real", "correo-inventado"])
def test_login_con_contrasena_de_mas_de_72_bytes_responde_el_401_de_siempre(cliente, credenciales_de_ximena,
                                                                           contrasena, correo_existe):
    correo = credenciales_de_ximena["username"] if correo_existe else "nadie@ejemplo.com"

    respuesta = cliente.post("/login", data={"username": correo, "password": contrasena})

    assert respuesta.status_code == 401
    assert respuesta.json() == {"detail": "Correo o contraseña incorrectos"}


def test_una_contrasena_larga_que_empieza_con_la_correcta_no_entra(cliente, credenciales_de_ximena, sesion_de_prueba):
    """bcrypt solo mira 72 bytes: una contraseña de 72 bytes más algo extra nunca debe contar como la correcta."""
    correcta = "c" * 72
    ximena = sesion_de_prueba.query(Bibliotecario).filter_by(correo=credenciales_de_ximena["username"]).one()
    ximena.contrasena_hash = hashear(correcta)
    sesion_de_prueba.flush()

    entra = cliente.post("/login", data={"username": ximena.correo, "password": correcta})
    con_extra = cliente.post("/login", data={"username": ximena.correo, "password": correcta + "extra"})

    assert entra.status_code == 200
    assert con_extra.status_code == 401


def test_login_con_un_caracter_nulo_en_el_correo_responde_401(cliente, monkeypatch):
    verificados = []
    monkeypatch.setattr(api, "verificar_contrasena", lambda contrasena, hash_guardado: verificados.append(hash_guardado))

    respuesta = cliente.post("/login", data={"username": "nadie\x00@ejemplo.com", "password": "lo-que-sea"})

    assert respuesta.status_code == 401
    assert respuesta.json() == {"detail": "Correo o contraseña incorrectos"}
    assert verificados == [HASH_PARA_CORREOS_QUE_NO_EXISTEN]  # también tarda lo mismo


def test_libros_con_skip_gigantesco_responde_422(cliente):
    respuesta = cliente.get("/libros", params={"skip": "99999999999999999999"})

    assert respuesta.status_code == 422
    error = respuesta.json()["detail"][0]
    assert (error["type"], error["loc"], error["ctx"]) == ("less_than_equal", ["query", "skip"], {"le": MAXIMO_SKIP})


def test_libros_con_el_skip_maximo_responde_200_sin_libros(cliente):
    respuesta = cliente.get("/libros", params={"skip": MAXIMO_SKIP})

    assert respuesta.status_code == 200
    assert respuesta.json() == []


def test_buscar_libros_con_un_caracter_nulo_responde_422(cliente):
    respuesta = cliente.get("/libros?titulo=Pedro%00Paramo")

    assert respuesta.status_code == 422
    error = respuesta.json()["detail"][0]
    assert (error["type"], error["loc"]) == ("value_error", ["query", "titulo"])
    assert error["msg"] == "Value error, La búsqueda no puede tener caracteres nulos"


@pytest.mark.parametrize("metodo", ["post", "put"])
def test_guardar_un_libro_con_un_caracter_nulo_en_el_nombre_responde_422(cliente, encabezado_con_token, metodo):
    datos = {**LIBRO_VALIDO, "nombre": "Balún\x00Canán"}
    ruta = "/libros" if metodo == "post" else "/libros/1"

    respuesta = cliente.request(metodo, ruta, json=datos, headers=encabezado_con_token)

    assert respuesta.status_code == 422
    error = respuesta.json()["detail"][0]
    assert (error["type"], error["loc"]) == ("value_error", ["body", "nombre"])
    assert error["msg"] == "Value error, El nombre no puede tener caracteres nulos"
