import json
from pathlib import Path

from sqlalchemy.orm import joinedload

from app.basedatos import Sesion
from app.catalogo import Catalogo
from app.config import obtener_configuracion
from app.modelos import Autor, Bibliotecario, Editorial, Libro
from app.portadas import isbn_a_13
from app.seguridad import hashear

# Metadatos de los clásicos, verificados con Open Library (ver docs/verificacion-catalogo.md).
# Solo metadatos: aquí no hay ni una página de ningún libro.
RUTA_CATALOGO_CLASICO = Path(__file__).resolve().parent / "datos" / "catalogo_clasicos.json"
# Versiones anteriores del catálogo usaban esta editorial cuando Open Library no registraba ninguna.
EDITORIAL_DE_RELLENO = "Sin editorial registrada"


def cargar_catalogo_clasico() -> list[dict]:
    return json.loads(RUTA_CATALOGO_CLASICO.read_text(encoding="utf-8"))["libros"]


def cargar_sagas() -> dict[tuple[str, str], tuple[str, int]]:
    """{(nombre, autor): (saga, número)}, de la sección "sagas" del JSON: el primer libro de cada lista es el 1."""
    sagas = json.loads(RUTA_CATALOGO_CLASICO.read_text(encoding="utf-8")).get("sagas", [])
    return {
        (nombre, saga["autor"]): (saga["saga"], numero)
        for saga in sagas
        for numero, nombre in enumerate(saga["libros"], start=1)
    }


def sembrar(sesion) -> int:
    """Siembra la base y completa el catálogo de clásicos. Devuelve cuántos libros agregó.

    Si la base está vacía, primero mete a Rulfo, Garro, sus editoriales, sus 3 libros y a Ximena.
    Después agrega los clásicos que falten. Se puede correr las veces que sea: nunca borra ni
    duplica un libro.
    """
    catalogo = Catalogo(sesion)
    agregados = 0
    if catalogo.total_libros() == 0:
        configuracion = obtener_configuracion()
        rulfo = Autor(nombre="Juan Rulfo")
        garro = Autor(nombre="Elena Garro")
        fce = Editorial(nombre="Fondo de Cultura Económica")
        mortiz = Editorial(nombre="Joaquín Mortiz")
        ximena = Bibliotecario(
            nombre="Ximena Ruvalcaba",
            turno="matutino",
            correo=configuracion.correo_bibliotecaria,
            contrasena_hash=hashear(configuracion.contrasena_bibliotecaria.get_secret_value()),
        )
        sesion.add_all([rulfo, garro, fce, mortiz, ximena])
        sesion.commit()

        catalogo.agregar_libro("Pedro Páramo", rulfo.id, fce.id)
        catalogo.agregar_libro("El llano en llamas", rulfo.id, fce.id)
        catalogo.agregar_libro("Los recuerdos del porvenir", garro.id, mortiz.id)
        agregados = 3

    return agregados + ampliar_catalogo(sesion, cargar_catalogo_clasico(), cargar_sagas())


def ampliar_catalogo(sesion, libros: list[dict], sagas: dict[tuple[str, str], tuple[str, int]] | None = None) -> int:
    """Agrega los libros de la lista que no estén ya (mismo nombre y autor). Devuelve cuántos agregó.

    A un libro que ya estaba solo se le llenan el ISBN, la categoría, el nivel y la saga (con su número, de
    `sagas`, como la da cargar_sagas) si los tenía vacíos; su nombre y su autor no se tocan. Una saga y número que
    ya tenga otro libro no se repite. Hay dos excepciones, para que una base sembrada con una versión
    anterior del catálogo quede al día sin pisar lo que se haya editado a mano:
    - si su ISBN es el ISBN-10 del ISBN-13 de la lista, se cambia al de 13 (es el mismo libro);
    - si tiene la editorial de relleno, toma la edición de la lista: su editorial y su ISBN.
    Al final, la editorial de relleno se quita si ya ningún libro la usa.
    """
    catalogo = Catalogo(sesion)
    autores = {autor.nombre: autor for autor in sesion.query(Autor)}
    editoriales = {editorial.nombre: editorial for editorial in sesion.query(Editorial)}
    ya_estaban = {
        (libro.nombre, libro.autor.nombre): libro
        for libro in sesion.query(Libro).options(joinedload(Libro.autor), joinedload(Libro.editorial))
    }
    isbns_usados = {libro.isbn for libro in ya_estaban.values() if libro.isbn}
    # (saga, número) ya ocupados: la base no deja dos libros en el mismo lugar de una saga.
    lugares_usados = {(libro.saga, libro.numero_en_saga) for libro in ya_estaban.values() if libro.saga}

    def lugar_en_saga(dato: dict, libro: Libro | None = None) -> tuple[str | None, int | None]:
        """La saga y el número del JSON, si el libro no tiene ya una y ese lugar está libre; si no, (None, None)."""
        lugar = (sagas or {}).get((dato["nombre"], dato["autor"]))
        if lugar is None or (libro is not None and libro.saga is not None) or lugar in lugares_usados:
            return None, None
        lugares_usados.add(lugar)
        return lugar

    def editorial_llamada(nombre: str) -> Editorial:
        editorial = editoriales.get(nombre)
        if editorial is None:
            editorial = editoriales[nombre] = Editorial(nombre=nombre)
            sesion.add(editorial)
        return editorial

    def cambiar_isbn(libro: Libro, isbn: str) -> None:
        isbns_usados.discard(libro.isbn)
        libro.isbn = isbn
        isbns_usados.add(isbn)

    agregados = 0
    for dato in libros:
        libro = ya_estaban.get((dato["nombre"], dato["autor"]))
        if libro is not None:
            nuevo_isbn_libre = dato["isbn"] not in isbns_usados
            if libro.editorial.nombre == EDITORIAL_DE_RELLENO and dato["editorial"] != EDITORIAL_DE_RELLENO:
                if nuevo_isbn_libre or libro.isbn == dato["isbn"]:
                    libro.editorial = editorial_llamada(dato["editorial"])
                    cambiar_isbn(libro, dato["isbn"])
            elif nuevo_isbn_libre and (libro.isbn is None or isbn_a_13(libro.isbn) == dato["isbn"]):
                cambiar_isbn(libro, dato["isbn"])
            libro.categoria = libro.categoria or dato["categoria"]
            libro.nivel_lectura = libro.nivel_lectura or dato["nivel_lectura"]
            saga, numero = lugar_en_saga(dato, libro)
            if saga is not None:
                libro.saga, libro.numero_en_saga = saga, numero
            continue
        if dato["isbn"] in isbns_usados:
            continue  # otro libro ya tiene ese ISBN: no se duplica

        autor = autores.get(dato["autor"])
        if autor is None:
            autor = autores[dato["autor"]] = Autor(nombre=dato["autor"])
            sesion.add(autor)
        editorial = editorial_llamada(dato["editorial"])
        sesion.flush()  # para que el autor y la editorial nuevos ya tengan id

        saga, numero = lugar_en_saga(dato)
        catalogo.agregar_libro(
            dato["nombre"], autor.id, editorial.id,
            isbn=dato["isbn"], categoria=dato["categoria"], nivel_lectura=dato["nivel_lectura"],
            saga=saga, numero_en_saga=numero,
        )
        isbns_usados.add(dato["isbn"])
        agregados += 1

    sesion.flush()
    relleno = editoriales.get(EDITORIAL_DE_RELLENO)
    if relleno is not None and relleno.id is not None \
            and sesion.query(Libro).filter_by(editorial_id=relleno.id).first() is None:
        sesion.delete(relleno)
    sesion.commit()
    return agregados


if __name__ == "__main__":
    with Sesion() as sesion:
        agregados = sembrar(sesion)
        if agregados:
            print(f"Se agregaron {agregados} libros al catálogo.")
        else:
            print("El catálogo ya estaba completo; no se agregó ningún libro.")
        print("Libros en el catálogo:", Catalogo(sesion).total_libros())
