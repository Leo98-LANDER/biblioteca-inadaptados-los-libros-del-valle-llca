from app.seguridad import hashear, verificar_contrasena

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


def test_la_tanda_skip_50_trae_lista_vacia_con_200(cliente):
    respuesta = cliente.get("/libros", params={"skip": 50})

    assert respuesta.status_code == 200
    assert respuesta.json() == []


def test_get_autores_sin_token_responde_200_con_id_y_nombre_ordenados_por_id(cliente):
    respuesta = cliente.get("/autores")

    assert respuesta.status_code == 200
    autores = respuesta.json()
    assert all(set(autor) == {"id", "nombre"} for autor in autores)
    ids = [autor["id"] for autor in autores]
    assert ids == sorted(ids)
    assert {"Juan Rulfo", "Elena Garro"} <= {autor["nombre"] for autor in autores}


def test_get_editoriales_sin_token_responde_200_con_id_y_nombre_ordenadas_por_id(cliente):
    respuesta = cliente.get("/editoriales")

    assert respuesta.status_code == 200
    editoriales = respuesta.json()
    assert all(set(editorial) == {"id", "nombre"} for editorial in editoriales)
    ids = [editorial["id"] for editorial in editoriales]
    assert ids == sorted(ids)
    assert {"Fondo de Cultura Económica", "Joaquín Mortiz"} <= {editorial["nombre"] for editorial in editoriales}


def test_get_raiz_sirve_el_front_en_html_sin_token(cliente):
    respuesta = cliente.get("/")

    assert respuesta.status_code == 200
    assert respuesta.headers["content-type"].startswith("text/html")
    assert "Biblioteca Inadaptados" in respuesta.text
    assert cliente.get("/app.js").status_code == 200
    assert cliente.get("/estilos.css").status_code == 200
