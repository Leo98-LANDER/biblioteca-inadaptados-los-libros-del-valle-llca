from datetime import date
from typing import Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator


# El mayor `skip` que aceptan los listados. Sin tope, un número que no cabe en el BIGINT de PostgreSQL (como
# 99999999999999999999) hacía fallar la consulta con un 500; así es un 422. Un millón sobra para esta biblioteca.
MAXIMO_SKIP = 1_000_000


def _rechazar_solo_espacios(valor: str, campo: str) -> str:
    if not valor.strip():
        raise ValueError(f"{campo} no puede ser solo espacios")
    return valor


def rechazar_nulos(valor: str | None, campo: str) -> str | None:
    """PostgreSQL no guarda ni compara textos con el carácter nulo (\\x00): sin esto, la consulta fallaba con un 500."""
    if valor is not None and "\x00" in valor:
        raise ValueError(f"{campo} no puede tener caracteres nulos")
    return valor


def _revisar_texto(valor: str, campo: str) -> str:
    """Para los textos que se guardan: sin caracteres nulos y no solo espacios."""
    return _rechazar_solo_espacios(rechazar_nulos(valor, campo), campo)


class AutorLeer(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nombre: str

class EditorialLeer(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nombre: str

class LibroLeer(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nombre: str
    autor_id: int
    editorial_id: int
    # null en los libros que no los tienen (por ejemplo, los dados de alta desde el panel).
    isbn: str | None = None
    categoria: str | None = None
    nivel_lectura: str | None = None
    saga: str | None = None
    numero_en_saga: int | None = None
    # False si el libro tiene un préstamo sin devolver. Nunca dice quién lo tiene.
    disponible: bool

class LibroCrear(BaseModel):
    nombre: str = Field(min_length=1, max_length=200)  # igual que String(200) en modelos.Libro
    autor_id: int = Field(ge=1)
    editorial_id: int

    @field_validator("nombre")
    @classmethod
    def no_solo_espacios(cls, valor: str)-> str:
        return _revisar_texto(valor, "El nombre")


class LibrosActualizar(LibroCrear):
    pass


class LibroGuardado(LibroCrear):
    """Lo que responden POST y PUT /libros: lo que se mandó, más el id del libro."""

    model_config = ConfigDict(from_attributes=True)

    id: int

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


# ---------- Recomendador del mostrador ----------

class RecomendacionPedir(BaseModel):
    gusto: str = Field(min_length=3, max_length=300)

    @field_validator("gusto")
    @classmethod
    def no_solo_espacios(cls, valor: str) -> str:
        return _rechazar_solo_espacios(valor, "El gusto")


class RecomendacionIA(BaseModel):
    """Una recomendación tal como la devuelve el modelo: puede traer un libro_id inventado."""

    libro_id: int
    motivo: str


class RespuestaIA(BaseModel):
    """El esquema de salida estructurada que se le pide a Gemini."""

    recomendaciones: list[RecomendacionIA]


class RecomendacionLeer(BaseModel):
    libro_id: int
    nombre: str
    motivo: str


# ---------- Lectores y préstamos ----------

# Los mismos valores que catalogo.NIVELES_DE_LECTURA (y que la regla ck_usuarios_grado de la base).
Grado = Literal["Secundaria", "Preparatoria", "Universidad"]


class LectorCrear(BaseModel):
    nombre: str = Field(min_length=1, max_length=100)  # igual que String(100) en modelos.Usuario
    edad: int = Field(ge=1, le=120)
    direccion: str = Field(min_length=1, max_length=200)
    grado: Grado | None = None

    @field_validator("nombre")
    @classmethod
    def nombre_no_solo_espacios(cls, valor: str) -> str:
        return _revisar_texto(valor, "El nombre")

    @field_validator("direccion")
    @classmethod
    def direccion_no_solo_espacios(cls, valor: str) -> str:
        return _revisar_texto(valor, "La dirección")


class LectorActualizar(LectorCrear):
    pass


class LectorLeer(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nombre: str
    edad: int
    direccion: str
    grado: str | None = None


class LectorEnLista(LectorLeer):
    prestamos_activos: int
    lector_frecuente: bool


class PrestamoPedir(BaseModel):
    # extra="forbid": el plazo siempre es de 14 días, así que mandar fecha_entrega (o cualquier otro campo) es un 422.
    model_config = ConfigDict(extra="forbid")

    lector_id: int = Field(ge=1)
    libro_id: int = Field(ge=1)


class LibroDeLaSaga(BaseModel):
    id: int
    nombre: str
    disponible: bool


class PrestamoLeer(BaseModel):
    id: int
    libro_id: int
    libro_nombre: str
    lector_id: int
    lector_nombre: str
    fecha_inicio: date
    fecha_entrega: date
    fecha_devolucion: date | None
    # Los tres de abajo solo cuentan mientras el préstamo sigue activo: en uno devuelto son false, null y false.
    vencido: bool
    dias_restantes: int | None
    por_vencer: bool
    siguiente_de_la_saga: LibroDeLaSaga | None


class SiguienteInsignia(BaseModel):
    nombre: str
    faltan: int


class AvanceDeSaga(BaseModel):
    saga: str
    leidos: int
    total: int


class LectorDetalle(LectorEnLista):
    libros_leidos: int
    insignias: list[str]
    siguiente_insignia: SiguienteInsignia | None
    sagas: list[AvanceDeSaga]
    libros_que_tiene: list[PrestamoLeer]
    historial: list[PrestamoLeer]


# Para los parámetros de búsqueda (?titulo=, ?nombre=): Annotated[str | None, Query(...), BUSQUEDA_SIN_NULOS].
BUSQUEDA_SIN_NULOS = AfterValidator(lambda valor: rechazar_nulos(valor, "La búsqueda"))
