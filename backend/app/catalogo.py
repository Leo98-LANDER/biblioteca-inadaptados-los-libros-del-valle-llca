from app.modelos import Libro
from app.excepciones import LibroNoEncontradoError

# Los valores que usa el catálogo de clásicos (backend/datos/catalogo_clasicos.json).
CATEGORIAS = ("Narrativa", "Fantasía", "Ciencia ficción", "Terror y misterio", "Poesía", "Teatro", "Ensayo")
NIVELES_DE_LECTURA = ("Secundaria", "Preparatoria", "Universidad")


class Catalogo:
    def __init__(self, sesion):
        self._sesion = sesion

    def agregar_libro(self, nombre, autor_id, editorial_id, isbn=None, categoria=None, nivel_lectura=None):
        libro = Libro(
            nombre=nombre, autor_id=autor_id, editorial_id=editorial_id,
            isbn=isbn, categoria=categoria, nivel_lectura=nivel_lectura,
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
