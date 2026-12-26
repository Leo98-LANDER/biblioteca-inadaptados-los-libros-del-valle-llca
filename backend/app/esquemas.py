from pydantic import BaseModel, ConfigDict, Field, field_validator


def _rechazar_solo_espacios(valor: str, campo: str) -> str:
    if not valor.strip():
        raise ValueError(f"{campo} no puede ser solo espacios")
    return valor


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

class LibroCrear(BaseModel):
    nombre: str = Field(min_length=1, max_length=200)  # igual que String(200) en modelos.Libro
    autor_id: int = Field(ge=1)
    editorial_id: int

    @field_validator("nombre")
    @classmethod
    def no_solo_espacios(cls, valor: str)-> str:
        return _rechazar_solo_espacios(valor, "El nombre")


class LibrosActualizar(LibroCrear):
    pass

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
