"""Configuración del proyecto.

Se lee de backend/.env. Una variable de entorno del sistema con el mismo nombre tiene prioridad
sobre el archivo (así es como las pruebas cambian la base a la que se conectan).
"""
from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr, ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Ruta absoluta: .env se encuentra igual sin importar desde qué carpeta se corra el proyecto.
RUTA_ENV = Path(__file__).resolve().parent.parent / ".env"
MODELO_GEMINI_POR_OMISION = "gemini-3.5-flash-lite"
# Claves que circulan en el material de la clase y en .env.example: cualquiera las conoce, así que con
# ellas cualquiera podría firmar un token. Se rechazan aunque sean largas.
CLAVES_DE_EJEMPLO = ("cambia-esta-clave-antes-de-usarla-en-serio", "cambia-esta-clave")
# La contraseña de la bibliotecaria que trae .env.example: está en el repositorio, así que cualquiera podría
# iniciar sesión con ella. También se rechaza.
CONTRASENAS_DE_EJEMPLO = ("cambia-esta-contrasena",)
# bcrypt solo acepta contraseñas de hasta 72 bytes (en UTF-8). seguridad.verificar_contrasena también lo usa.
MAXIMO_BYTES_CONTRASENA = 72
COMO_GENERAR_LA_CLAVE = 'python -c "import secrets; print(secrets.token_urlsafe(48))"'

# Lo que se le dice a quien arranca el servidor cuando una variable de backend/.env no sirve.
TRADUCCIONES_DE_ERRORES = {
    "missing": "falta",
    "too_short": "es muy corta: necesita al menos {min_length} caracteres",
    "string_too_short": "es muy corta: necesita al menos {min_length} caracteres",
    "extra_forbidden": "no es una variable conocida (¿una errata?)",
    "int_parsing": "tiene que ser un número entero",
    "greater_than_equal": "tiene que ser al menos {ge}",
}


class ErrorDeConfiguracion(Exception):
    """backend/.env tiene algún problema. El mensaje dice cuál, en español, sin mostrar ningún valor."""

    def __init__(self, error: ValidationError):
        lineas = ["Hay problemas en backend/.env:"]
        for problema in error.errors():
            variable = str(problema["loc"][0]).upper() if problema["loc"] else "?"
            if problema["type"] == "value_error":
                texto = str(problema["ctx"]["error"])
            else:
                plantilla = TRADUCCIONES_DE_ERRORES.get(problema["type"], problema["msg"])
                texto = plantilla.format(**problema.get("ctx", {}))
            lineas.append(f"  - {variable}: {texto}")
            if variable == "CLAVE_SECRETA":
                lineas.append(f"    Genera una propia con:  {COMO_GENERAR_LA_CLAVE}")
            if variable == "CONTRASENA_BIBLIOTECARIA" and problema["type"] == "value_error":
                lineas.append("    Cámbiala en backend/.env antes de iniciar: es con la que la bibliotecaria entra a El Concilio.")
        super().__init__("\n".join(lineas))


class Configuracion(BaseSettings):
    # Los nombres en .env van en mayúsculas (URL_BASE_DE_DATOS); pydantic-settings no distingue
    # mayúsculas de minúsculas. Una variable desconocida en .env es un error: así se detectan erratas.
    model_config = SettingsConfigDict(env_file=RUTA_ENV, env_file_encoding="utf-8")

    # Las URL llevan la contraseña de PostgreSQL: SecretStr para que no salgan al imprimir la configuración.
    url_base_de_datos: SecretStr
    url_base_de_pruebas: SecretStr
    clave_secreta: SecretStr = Field(min_length=32)
    minutos_vigencia: int = Field(default=30, ge=1)
    correo_bibliotecaria: str
    contrasena_bibliotecaria: SecretStr
    # El recomendador (app/ia.py). Sin key la API arranca igual y /recomendaciones responde 503.
    gemini_api_key: SecretStr | None = None
    modelo_gemini: str = MODELO_GEMINI_POR_OMISION

    @field_validator("clave_secreta")
    @classmethod
    def no_es_una_clave_de_ejemplo(cls, valor: SecretStr) -> SecretStr:
        if valor.get_secret_value().strip().lower() in CLAVES_DE_EJEMPLO:
            raise ValueError("es una clave de ejemplo que cualquiera conoce: pon una aleatoria")
        return valor

    @field_validator("contrasena_bibliotecaria")
    @classmethod
    def no_es_la_contrasena_de_ejemplo(cls, valor: SecretStr) -> SecretStr:
        if valor.get_secret_value().strip().lower() in CONTRASENAS_DE_EJEMPLO:
            raise ValueError("es la contraseña de ejemplo de .env.example, que cualquiera conoce: pon una propia")
        if len(valor.get_secret_value().encode("utf-8")) > MAXIMO_BYTES_CONTRASENA:
            raise ValueError(
                f"pasa de {MAXIMO_BYTES_CONTRASENA} bytes, el máximo que acepta bcrypt: usa una más corta "
                "(cada letra con acento, ñ o símbolo especial cuenta como 2 bytes o más)"
            )
        return valor

    @field_validator("modelo_gemini")
    @classmethod
    def modelo_vacio_usa_el_de_omision(cls, valor: str) -> str:
        # "MODELO_GEMINI=" sin valor en .env cuenta como no ponerla.
        return valor.strip() or MODELO_GEMINI_POR_OMISION


def leer_configuracion(**valores) -> Configuracion:
    """Lee y valida la configuración. Si algo falla, lanza ErrorDeConfiguracion con un mensaje claro.

    `from None` oculta el error original de Pydantic: ese repite los valores (incluida la clave).
    """
    try:
        return Configuracion(**valores)
    except ValidationError as error:
        raise ErrorDeConfiguracion(error) from None


@lru_cache
def obtener_configuracion() -> Configuracion:
    """La configuración se lee una sola vez, la primera vez que alguien la pide."""
    return leer_configuracion()
