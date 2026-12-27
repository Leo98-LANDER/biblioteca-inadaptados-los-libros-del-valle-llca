from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import obtener_configuracion

motor = create_engine(obtener_configuracion().url_base_de_datos.get_secret_value())
Sesion = sessionmaker(bind=motor)


class Base(DeclarativeBase):
    pass


def _motor_administrador(url: str) -> Engine:
    """Motor hacia la base 'postgres' del mismo servidor: desde ahí se crean o borran otras bases."""
    return create_engine(make_url(url).set(database="postgres"), isolation_level="AUTOCOMMIT")


def crear_base_si_no_existe(url: str) -> bool:
    """Crea la base de datos de `url` si no existe. Devuelve True si la creó."""
    nombre = make_url(url).database
    administrador = _motor_administrador(url)
    try:
        with administrador.connect() as conexion:
            existe = conexion.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :nombre"), {"nombre": nombre}
            ).scalar()
            if not existe:
                conexion.execute(text(f'CREATE DATABASE "{nombre}"'))
    finally:
        administrador.dispose()
    return not existe


def borrar_base(url: str) -> None:
    """Borra la base de datos de `url`, aunque haya conexiones abiertas a ella."""
    nombre = make_url(url).database
    administrador = _motor_administrador(url)
    try:
        with administrador.connect() as conexion:
            conexion.execute(text(f'DROP DATABASE IF EXISTS "{nombre}" WITH (FORCE)'))
    finally:
        administrador.dispose()


def obtener_sesion():
    sesion = Sesion()
    try:
        yield sesion
    finally:
        sesion.close()
