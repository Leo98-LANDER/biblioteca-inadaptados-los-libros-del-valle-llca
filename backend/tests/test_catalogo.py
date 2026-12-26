"""El catálogo de clásicos: el archivo de datos, la siembra y lo que devuelve la API."""
from collections import Counter

from app.catalogo import CATEGORIAS, NIVELES_DE_LECTURA, Catalogo
from app.modelos import Autor, Editorial, Libro
from semilla import EDITORIAL_DE_RELLENO, ampliar_catalogo, cargar_catalogo_clasico, sembrar

CAMPOS = {"nombre", "autor", "editorial", "isbn", "categoria", "nivel_lectura", "edicion_open_library"}


def isbn_valido(isbn: str) -> bool:
    """Revisa el dígito de control de un ISBN-13 o un ISBN-10."""
    if len(isbn) == 13 and isbn.isdigit():
        suma = sum(int(d) * (1 if i % 2 == 0 else 3) for i, d in enumerate(isbn[:12]))
        return (10 - suma % 10) % 10 == int(isbn[12])
    if len(isbn) == 10 and isbn[:9].isdigit() and (isbn[9].isdigit() or isbn[9] == "X"):
        suma = sum((10 - i) * (10 if c == "X" else int(c)) for i, c in enumerate(isbn))
        return suma % 11 == 0
    return False


def test_el_archivo_de_clasicos_trae_unos_200_libros_completos_y_validos():
    libros = cargar_catalogo_clasico()

    assert 190 <= len(libros) <= 210
    for libro in libros:
        assert set(libro) == CAMPOS, libro["nombre"]
        assert all(isinstance(libro[campo], str) and libro[campo].strip() for campo in CAMPOS), libro["nombre"]
        assert libro["categoria"] in CATEGORIAS, libro["nombre"]
        assert libro["nivel_lectura"] in NIVELES_DE_LECTURA, libro["nombre"]
        assert isbn_valido(libro["isbn"]), f"ISBN mal formado: {libro['nombre']} {libro['isbn']}"
        assert len(libro["isbn"]) == 13, f"ISBN de 10 dígitos: {libro['nombre']} {libro['isbn']}"
        assert libro["editorial"] != EDITORIAL_DE_RELLENO, libro["nombre"]
        assert libro["edicion_open_library"].startswith("/books/OL"), libro["nombre"]
        assert len(libro["nombre"]) <= 200 and len(libro["autor"]) <= 100 and len(libro["editorial"]) <= 100


def test_el_archivo_de_clasicos_no_repite_libros_ni_isbn():
    libros = cargar_catalogo_clasico()

    repetidos = [clave for clave, n in Counter((l["nombre"], l["autor"]) for l in libros).items() if n > 1]
    isbn_repetidos = [isbn for isbn, n in Counter(l["isbn"] for l in libros).items() if n > 1]
    assert repetidos == []
    assert isbn_repetidos == []


def test_el_archivo_de_clasicos_trae_las_sagas_completas():
    titulos_por_autor = {}
    for libro in cargar_catalogo_clasico():
        titulos_por_autor.setdefault(libro["autor"], set()).add(libro["nombre"])

    assert {"El hobbit", "La Comunidad del Anillo", "Las dos torres", "El retorno del rey"} \
        <= titulos_por_autor["J. R. R. Tolkien"]
    assert {
        "El sobrino del mago", "El león, la bruja y el armario", "El caballo y el muchacho",
        "El príncipe Caspian", "La travesía del Viajero del Alba", "La silla de plata", "La última batalla",
    } <= titulos_por_autor["C. S. Lewis"]
    assert len({t for t in titulos_por_autor["J. K. Rowling"] if t.startswith("Harry Potter")}) == 7


def test_el_archivo_de_clasicos_reparte_los_libros_entre_categorias_niveles_y_autores():
    libros = cargar_catalogo_clasico()
    por_categoria = Counter(l["categoria"] for l in libros)
    por_nivel = Counter(l["nivel_lectura"] for l in libros)
    por_autor = Counter(l["autor"] for l in libros)

    assert set(por_categoria) == set(CATEGORIAS)
    assert all(por_nivel[nivel] >= 30 for nivel in NIVELES_DE_LECTURA)
    assert len(por_autor) >= 100
    assert max(por_autor.values()) <= 10  # ningún autor acapara el catálogo


def test_la_base_de_pruebas_tiene_el_catalogo_completo_sin_duplicados(sesion_de_prueba):
    libros = sesion_de_prueba.query(Libro).all()
    isbns = [libro.isbn for libro in libros if libro.isbn]

    assert len(libros) >= len(cargar_catalogo_clasico())
    assert max(Counter((l.nombre, l.autor_id) for l in libros).values()) == 1
    assert len(isbns) == len(set(isbns))


def test_los_libros_que_ya_estaban_siguen_ahi_una_sola_vez_y_con_sus_datos(sesion_de_prueba):
    rulfo = sesion_de_prueba.query(Autor).filter_by(nombre="Juan Rulfo").one()
    pedro_paramo = sesion_de_prueba.query(Libro).filter_by(nombre="Pedro Páramo", autor_id=rulfo.id).all()

    assert len(pedro_paramo) == 1
    assert pedro_paramo[0].editorial.nombre == "Fondo de Cultura Económica"
    assert pedro_paramo[0].categoria == "Narrativa"


def test_volver_a_sembrar_no_agrega_ni_borra_libros(sesion_de_prueba):
    antes = Catalogo(sesion_de_prueba).total_libros()

    assert sembrar(sesion_de_prueba) == 0
    assert Catalogo(sesion_de_prueba).total_libros() == antes


def test_ampliar_el_catalogo_completa_un_libro_que_ya_estaba_sin_duplicarlo(sesion_de_prueba):
    autora = Autor(nombre="Autora de prueba")
    editorial = Editorial(nombre="Editorial de prueba")
    sesion_de_prueba.add_all([autora, editorial])
    sesion_de_prueba.flush()
    libro = Catalogo(sesion_de_prueba).agregar_libro("Un libro de prueba", autora.id, editorial.id)
    dato = {"nombre": "Un libro de prueba", "autor": "Autora de prueba", "editorial": "Otra editorial",
            "isbn": "9780000000002", "categoria": "Poesía", "nivel_lectura": "Universidad"}

    assert ampliar_catalogo(sesion_de_prueba, [dato]) == 0
    assert sesion_de_prueba.query(Libro).filter_by(nombre="Un libro de prueba").count() == 1
    assert (libro.isbn, libro.categoria, libro.nivel_lectura) == ("9780000000002", "Poesía", "Universidad")
    assert libro.editorial.nombre == "Editorial de prueba"  # la editorial que tenía no se toca


def test_ampliar_el_catalogo_pasa_un_isbn_10_a_13_y_cambia_la_editorial_de_relleno(sesion_de_prueba):
    # Así quedó una base sembrada con la versión anterior del catálogo.
    datos = {d["nombre"]: d for d in cargar_catalogo_clasico()}
    duarte = sesion_de_prueba.query(Libro).filter_by(nombre="La familia de Pascual Duarte").one()
    batalla = sesion_de_prueba.query(Libro).filter_by(nombre="La última batalla").one()
    relleno = Editorial(nombre=EDITORIAL_DE_RELLENO)
    sesion_de_prueba.add(relleno)
    duarte.isbn = "8423307328"
    batalla.editorial, batalla.isbn = relleno, "9789561308329"
    sesion_de_prueba.flush()
    antes = Catalogo(sesion_de_prueba).total_libros()

    assert ampliar_catalogo(sesion_de_prueba, list(datos.values())) == 0
    assert Catalogo(sesion_de_prueba).total_libros() == antes
    assert duarte.isbn == "9788423307326" == datos["La familia de Pascual Duarte"]["isbn"]
    assert (batalla.editorial.nombre, batalla.isbn) == ("Destino", datos["La última batalla"]["isbn"])
    assert sesion_de_prueba.query(Editorial).filter_by(nombre=EDITORIAL_DE_RELLENO).first() is None


def test_ampliar_el_catalogo_no_pisa_una_editorial_ni_un_isbn_editados_a_mano(sesion_de_prueba):
    pedro_paramo = sesion_de_prueba.query(Libro).filter_by(nombre="Pedro Páramo").one()
    mortiz = sesion_de_prueba.query(Editorial).filter_by(nombre="Joaquín Mortiz").one()
    pedro_paramo.editorial, pedro_paramo.isbn = mortiz, "9786071600004"
    sesion_de_prueba.flush()

    ampliar_catalogo(sesion_de_prueba, cargar_catalogo_clasico())

    assert (pedro_paramo.editorial.nombre, pedro_paramo.isbn) == ("Joaquín Mortiz", "9786071600004")


def test_get_libros_trae_isbn_categoria_y_nivel(cliente):
    respuesta = cliente.get("/libros", params={"limit": 100})

    assert respuesta.status_code == 200
    libros = respuesta.json()
    assert len(libros) == 100
    assert all({"isbn", "categoria", "nivel_lectura"} <= set(libro) for libro in libros)
    assert all(libro["categoria"] in CATEGORIAS for libro in libros)


def test_editar_un_libro_desde_el_panel_conserva_su_isbn_categoria_y_nivel(
    cliente, encabezado_con_token, sesion_de_prueba
):
    libro = sesion_de_prueba.query(Libro).filter(Libro.isbn.is_not(None)).order_by(Libro.id).first()
    antes = (libro.isbn, libro.categoria, libro.nivel_lectura)
    cuerpo = {"nombre": f"{libro.nombre} (edición revisada)", "autor_id": libro.autor_id,
              "editorial_id": libro.editorial_id}

    respuesta = cliente.put(f"/libros/{libro.id}", json=cuerpo, headers=encabezado_con_token)

    assert respuesta.status_code == 200
    despues = cliente.get(f"/libros/{libro.id}").json()
    assert despues["nombre"] == cuerpo["nombre"]
    assert (despues["isbn"], despues["categoria"], despues["nivel_lectura"]) == antes
