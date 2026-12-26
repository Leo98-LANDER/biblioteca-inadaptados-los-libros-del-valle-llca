class LibroNoEncontradoError(Exception):
    pass


class ErrorDelProveedorIA(Exception):
    """Un fallo del recomendador, ya traducido: api.py lo responde tal cual como HTTP."""

    def __init__(self, codigo: int, mensaje: str):
        super().__init__(mensaje)
        self.codigo = codigo
        self.mensaje = mensaje


class ErrorAlDescargarPortada(Exception):
    """Open Library no respondió (red caída, tiempo agotado o error del servidor)."""

    def __init__(self, isbn: str):
        super().__init__(f"No se pudo descargar la portada del ISBN {isbn}")
        self.isbn = isbn


# ---------- Lectores y préstamos (app/prestamos.py); app/rutas_prestamos.py los responde como HTTP ----------

class NoEncontradoError(Exception):
    """No existe el lector, el libro o el préstamo que se pidió: 404."""


class ConflictoDePrestamoError(Exception):
    """El préstamo o la devolución rompería una regla del mostrador: 409."""
