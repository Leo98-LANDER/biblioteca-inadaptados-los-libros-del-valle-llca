"""Configuración del proyecto.

Se lee de backend/.env. Una variable de entorno del sistema con el mismo nombre tiene prioridad
sobre el archivo (así es como las pruebas cambian la base a la que se conectan).
"""
from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# Ruta absoluta: .env se encuentra igual sin importar desde qué carpeta se corra el proyecto.
RUTA_ENV = Path(__file__).resolve().parent.parent / ".env"


class Configuracion(BaseSettings):
    # Los nombres en .env van en mayúsculas (URL_BASE_DE_DATOS); pydantic-settings no distingue
    # mayúsculas de minúsculas. Una variable desconocida en .env es un error: así se detectan erratas.
    model_config = SettingsConfigDict(env_file=RUTA_ENV, env_file_encoding="utf-8")

    url_base_de_datos: str
    url_base_de_pruebas: str
    clave_secreta: SecretStr = Field(min_length=32)
    minutos_vigencia: int = Field(default=30, ge=1)
    correo_bibliotecaria: str
    contrasena_bibliotecaria: SecretStr


@lru_cache
def obtener_configuracion() -> Configuracion:
    """La configuración se lee una sola vez, la primera vez que alguien la pide."""
    return Configuracion()
