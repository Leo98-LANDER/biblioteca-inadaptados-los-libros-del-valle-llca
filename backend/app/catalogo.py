import unicodedata

from sqlalchemy import func

from app.modelos import Libro
from app.excepciones import LibroNoEncontradoError

# Los valores que usa el catálogo de clásicos (backend/datos/catalogo_clasicos.json).
CATEGORIAS = ("Narrativa", "Fantasía", "Ciencia ficción", "Terror y misterio", "Poesía", "Teatro", "Ensayo")
NIVELES_DE_LECTURA = ("Secundaria", "Preparatoria", "Universidad")


def quitar_acentos(texto: str) -> str:
    """'Pedro Páramo' -> 'Pedro Paramo'. También quita diéresis, tildes y cedillas (ñ -> n, ç -> c)."""
    descompuesto = unicodedata.normalize("NFD", texto)
    return unicodedata.normalize("NFC", "".join(c for c in descompuesto if not unicodedata.combining(c)))


# Las letras que en la base se cambian por su versión sin acento, con translate() de PostgreSQL. Así no hace
# falta instalar la extensión unaccent. SIN_ACENTO sale de quitar_acentos, así que las dos listas siempre cuadran.
CON_ACENTO = "áàâäãåéèêëíìîïóòôöõúùûüñçýÿÁÀÂÄÃÅÉÈÊËÍÌÎÏÓÒÔÖÕÚÙÛÜÑÇÝŸ"
SIN_ACENTO = "".join(quitar_acentos(letra) for letra in CON_ACENTO)


def contiene_sin_acentos(columna, texto: str):
    """La condición "`columna` contiene `texto`", sin distinguir mayúsculas ni acentos.

    % y _ se buscan como letras normales, no como comodines de LIKE.
    """
    buscado = quitar_acentos(texto).replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return func.translate(columna, CON_ACENTO, SIN_ACENTO).ilike(f"%{buscado}%", escape="\\")


def filtro_por_titulo(titulo: str):
    """La condición "el nombre del libro contiene `titulo`", sin distinguir mayúsculas ni acentos."""
    return contiene_sin_acentos(Libro.nombre, titulo)


class Catalogo:
    def __init__(self, sesion):
        self._sesion = sesion

    def agregar_libro(self, nombre, autor_id, editorial_id, isbn=None, categoria=None, nivel_lectura=None,
                      saga=None, numero_en_saga=None):
        libro = Libro(
            nombre=nombre, autor_id=autor_id, editorial_id=editorial_id,
            isbn=isbn, categoria=categoria, nivel_lectura=nivel_lectura,
            saga=saga, numero_en_saga=numero_en_saga,
        )
        self._sesion.add(libro)
        self._sesion.commit()
        return libro

    def listar_libros(self):
        libros_list = []
        for libro in self._sesion.query(Libro).order_by(Libro.id).all():
            libros_list.append(libro.mostrar())
        return libros_list

    def buscar(self, libro_id):
        libro = self._sesion.get(Libro, libro_id)
        if libro is None:
            raise LibroNoEncontradoError(f"No existe un libro con id {libro_id}")
        return libro

    def total_libros(self):
        return self._sesion.query(Libro).count()
