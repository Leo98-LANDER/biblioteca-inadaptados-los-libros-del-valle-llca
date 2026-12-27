"""Preparación de las pruebas.

Las pruebas usan su propia base (URL_BASE_DE_PRUEBAS), nunca la de desarrollo. Antes de correr:
la crean si no existe, le aplican las migraciones y la siembran si está vacía. Cada prueba corre
dentro de una transacción que se deshace al terminar, así que la base queda igual corrida tras corrida.
"""
import os
from pathlib import Path

import pytest

from app.config import Configuracion

# Esto tiene que pasar ANTES de importar cualquier otro módulo de app: el motor de app.basedatos se
# crea al importarse, con la URL_BASE_DE_DATOS que haya en ese momento. Una variable de entorno
# tiene prioridad sobre .env, así que aquí la apuntamos a la base de pruebas.
_configuracion = Configuracion()
if _configuracion.url_base_de_pruebas.get_secret_value() == _configuracion.url_base_de_datos.get_secret_value():
    raise RuntimeError("URL_BASE_DE_PRUEBAS tiene que ser distinta de URL_BASE_DE_DATOS en .env")
os.environ["URL_BASE_DE_DATOS"] = _configuracion.url_base_de_pruebas.get_secret_value()

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.api import app  # noqa: E402
from app.basedatos import Sesion, crear_base_si_no_existe, motor, obtener_sesion  # noqa: E402
from semilla import sembrar  # noqa: E402

RAIZ_BACKEND = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session", autouse=True)
def base_de_pruebas():
    """Crea la base de pruebas si no existe, la migra y la siembra si está vacía."""
    crear_base_si_no_existe(_configuracion.url_base_de_pruebas.get_secret_value())
    command.upgrade(Config(str(RAIZ_BACKEND / "alembic.ini")), "head")
    with Sesion() as sesion:
        sembrar(sesion)
    yield
    motor.dispose()


@pytest.fixture
def sesion_de_prueba():
    """Una sesión cuyos cambios se deshacen al terminar la prueba.

    Con join_transaction_mode="create_savepoint", el commit() que hacen las rutas solo cierra un
    punto de guardado; la transacción de afuera sigue abierta y aquí se deshace completa.
    """
    conexion = motor.connect()
    transaccion = conexion.begin()
    sesion = Session(bind=conexion, join_transaction_mode="create_savepoint")
    yield sesion
    sesion.close()
    transaccion.rollback()
    conexion.close()


@pytest.fixture
def cliente(sesion_de_prueba):
    app.dependency_overrides[obtener_sesion] = lambda: sesion_de_prueba
    yield TestClient(app)
    app.dependency_overrides.clear()


class ClienteDeGeminiBloqueado:
    """Ocupa el lugar de genai.Client en todas las pruebas: si alguien lo crea, la prueba falla."""

    def __init__(self, *args, **kwargs):
        pytest.fail("Una prueba intentó llamar a Gemini de verdad")


@pytest.fixture(autouse=True)
def sin_gemini_de_verdad(monkeypatch):
    """Ninguna prueba sale a internet ni gasta créditos."""
    from app import ia

    monkeypatch.setattr(ia.genai, "Client", ClienteDeGeminiBloqueado)
    # La pausa antes de reintentar no se espera de verdad: las pruebas que la revisan la anotan.
    monkeypatch.setattr(ia, "_pausar", lambda segundos: None)


@pytest.fixture(autouse=True)
def sin_open_library_de_verdad(monkeypatch, tmp_path):
    """Ninguna prueba descarga portadas de verdad, y la caché va a una carpeta temporal."""
    from app import portadas

    def descarga_bloqueada(*args, **kwargs):
        pytest.fail("Una prueba intentó descargar una portada de Open Library de verdad")

    monkeypatch.setattr(portadas.requests, "get", descarga_bloqueada)
    monkeypatch.setattr(portadas, "CARPETA_CACHE", tmp_path / "cache_portadas")


@pytest.fixture
def recomendador_falso():
    """Cambia la función que recomienda por la que reciba: recomendador_falso(funcion)."""
    from app.api import obtener_recomendador

    def poner(funcion):
        app.dependency_overrides[obtener_recomendador] = lambda: funcion

    return poner


@pytest.fixture
def credenciales_de_ximena():
    return {
        "username": _configuracion.correo_bibliotecaria,
        "password": _configuracion.contrasena_bibliotecaria.get_secret_value(),
    }


@pytest.fixture
def encabezado_con_token(cliente, credenciales_de_ximena):
    respuesta = cliente.post("/login", data=credenciales_de_ximena)
    return {"Authorization": f"Bearer {respuesta.json()['access_token']}"}
