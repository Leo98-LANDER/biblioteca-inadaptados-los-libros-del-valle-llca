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
