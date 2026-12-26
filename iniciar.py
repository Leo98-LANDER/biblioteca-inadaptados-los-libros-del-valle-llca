"""Arranca la Biblioteca Inadaptados en cualquier computadora con Python 3.14 y PostgreSQL.

    python iniciar.py                 prepara todo y levanta la API
    python iniciar.py --desde-cero    además borra la base de desarrollo y la vuelve a crear

Pasos, en orden:
  1. Crea backend/.venv si no existe e instala backend/requirements.txt si cambió.
     Luego se vuelve a ejecutar con el Python de ese entorno.
  2. Si no existe backend/.env, lo copia de backend/.env.example con una CLAVE_SECRETA
     aleatoria y se detiene para que lo revises.
  3. Crea la base si no existe, aplica las migraciones y agrega los libros que falten.
  4. Levanta la API en http://127.0.0.1:8000 hasta que presiones Ctrl+C.

Funciona igual en Windows, macOS y Linux. Solo usa la biblioteca estándar hasta el paso 1;
lo demás se importa ya dentro del entorno.
"""
import argparse
import hashlib
import re
import secrets
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
BACKEND = RAIZ / "backend"
ENTORNO = BACKEND / ".venv"
REQUISITOS = BACKEND / "requirements.txt"
FIRMA_REQUISITOS = ENTORNO / "requisitos_instalados.sha256"
ARCHIVO_ENV = BACKEND / ".env"
ARCHIVO_ENV_EJEMPLO = BACKEND / ".env.example"
ANFITRION = "127.0.0.1"
PUERTO = 8000
VERSION_MINIMA = (3, 14)

TRADUCCIONES_DE_ERRORES = {
    "missing": "falta",
    "too_short": "es muy corta: necesita al menos {min_length} caracteres",
    "string_too_short": "es muy corta: necesita al menos {min_length} caracteres",
    "extra_forbidden": "no es una variable conocida (¿una errata?)",
    "int_parsing": "tiene que ser un número entero",
    "greater_than_equal": "tiene que ser al menos {ge}",
}


# --- Paso 1: el entorno virtual ----------------------------------------------------------------

def python_del_entorno() -> Path:
    if sys.platform == "win32":
        return ENTORNO / "Scripts" / "python.exe"
    return ENTORNO / "bin" / "python"


def estamos_en_el_entorno() -> bool:
    return Path(sys.prefix).resolve() == ENTORNO.resolve()


def preparar_entorno() -> None:
    """Crea backend/.venv si falta e instala requirements.txt si cambió desde la última vez."""
    if not python_del_entorno().exists():
        print("Creando el entorno virtual en backend/.venv ...", flush=True)
        subprocess.run([sys.executable, "-m", "venv", str(ENTORNO)], check=True)

    firma = hashlib.sha256(REQUISITOS.read_bytes()).hexdigest()
    if FIRMA_REQUISITOS.exists() and FIRMA_REQUISITOS.read_text() == firma:
        return
    print("Instalando las dependencias de backend/requirements.txt ...", flush=True)
    subprocess.run(
        [str(python_del_entorno()), "-m", "pip", "install", "--quiet",
         "--disable-pip-version-check", "-r", str(REQUISITOS)],
        check=True,
    )
    FIRMA_REQUISITOS.write_text(firma)


def correr_dentro_del_entorno() -> int:
    """Vuelve a ejecutar este archivo con el Python de backend/.venv y espera a que termine."""
    sys.stdout.flush()  # que lo impreso hasta aquí salga antes que lo que imprima el hijo
    proceso = subprocess.Popen([str(python_del_entorno()), str(Path(__file__).resolve()), *sys.argv[1:]])
    while True:
        try:
            return proceso.wait()
        except KeyboardInterrupt:
            # El Ctrl+C también le llega al proceso hijo, que apaga la API por su cuenta.
            # Aquí solo esperamos a que termine limpio.
            continue


# --- Paso 2: el archivo .env -------------------------------------------------------------------

def preparar_env() -> bool:
    """Si no existe .env lo crea desde .env.example. Devuelve True si ya existía."""
    if ARCHIVO_ENV.exists():
        return True

    contenido = ARCHIVO_ENV_EJEMPLO.read_text(encoding="utf-8")
    contenido = re.sub(r"^CLAVE_SECRETA=.*$", f"CLAVE_SECRETA={secrets.token_urlsafe(48)}",
                       contenido, flags=re.MULTILINE)
    ARCHIVO_ENV.write_text(contenido, encoding="utf-8", newline="\n")
    print(
        "\nCreé backend/.env a partir de backend/.env.example, con una CLAVE_SECRETA aleatoria.\n"
        "Revísalo antes de seguir: pon la contraseña de tu PostgreSQL en URL_BASE_DE_DATOS y en\n"
        "URL_BASE_DE_PRUEBAS, y elige la CONTRASENA_BIBLIOTECARIA. Luego vuelve a correr:\n\n"
        "    python iniciar.py\n"
    )
    return False


def cargar_configuracion():
    from pydantic import ValidationError

    from app.config import obtener_configuracion

    try:
        return obtener_configuracion()
    except ValidationError as error:
        print("Hay problemas en backend/.env:")
        for problema in error.errors():
            variable = str(problema["loc"][0]).upper()
            plantilla = TRADUCCIONES_DE_ERRORES.get(problema["type"], problema["msg"])
            print(f"  - {variable}: {plantilla.format(**problema.get('ctx', {}))}")
        sys.exit(1)


# --- Paso 3: la base de datos ------------------------------------------------------------------

def confirmar_borrado(nombre_de_la_base: str) -> bool:
    try:
        respuesta = input(f"Esto BORRA la base «{nombre_de_la_base}» con todos sus datos. "
                          "Escribe 'si' para continuar: ")
    except EOFError:
        respuesta = ""
    # PowerShell antepone un BOM ("﻿") a lo que se le pasa por tubería: 'si' | python iniciar.py ...
    return respuesta.strip().lstrip("﻿").lower() in ("si", "sí")


def preparar_base(configuracion, desde_cero: bool) -> None:
    from alembic import command
    from alembic.config import Config
    from sqlalchemy.engine import make_url
    from sqlalchemy.exc import OperationalError

    from app.basedatos import Sesion, borrar_base, crear_base_si_no_existe
    from semilla import sembrar

    url = configuracion.url_base_de_datos
    nombre = make_url(url).database
    try:
        if desde_cero:
            borrar_base(url)
            print(f"Base «{nombre}» borrada.")
        if crear_base_si_no_existe(url):
            print(f"Base «{nombre}» creada.")
    except (OperationalError, UnicodeDecodeError):
        # Con PostgreSQL en español, psycopg2 a veces no puede leer el mensaje del servidor y lanza
        # UnicodeDecodeError en vez de OperationalError. Las dos significan lo mismo aquí.
        print(
            "No pude conectarme a PostgreSQL. Revisa que esté corriendo y que el usuario y la\n"
            "contraseña de URL_BASE_DE_DATOS en backend/.env sean correctos."
        )
        sys.exit(1)

    print("Aplicando migraciones ...")
    command.upgrade(Config(str(BACKEND / "alembic.ini")), "head")

    with Sesion() as sesion:
        agregados = sembrar(sesion)
        if agregados:
            print(f"Se agregaron {agregados} libros al catálogo.")
        else:
            print("El catálogo ya estaba completo; no se agregó ningún libro.")


# --- Paso 4: la API ----------------------------------------------------------------------------

def levantar_api() -> None:
    import uvicorn

    from app.api import app

    direccion = f"http://{ANFITRION}:{PUERTO}"
    print(
        f"\nEl sitio está en    {direccion}\n"
        f"La API responde en  {direccion}/salud\n"
        f"Documentación:      {direccion}/docs\n"
        f"Documentación alt.: {direccion}/redoc\n"
        "Presiona Ctrl+C para apagarla.\n",
        flush=True,
    )
    try:
        uvicorn.run(app, host=ANFITRION, port=PUERTO)
    except KeyboardInterrupt:
        pass
    print("API apagada.")


def main() -> int:
    analizador = argparse.ArgumentParser(description="Prepara y levanta la API de la Biblioteca Inadaptados.")
    analizador.add_argument("--desde-cero", action="store_true",
                            help="borra la base de desarrollo y la vuelve a crear (pide confirmación)")
    argumentos = analizador.parse_args()

    if sys.version_info < VERSION_MINIMA:
        print(f"Se necesita Python {VERSION_MINIMA[0]}.{VERSION_MINIMA[1]} o más nuevo; "
              f"este es {sys.version.split()[0]}.")
        return 1

    preparar_entorno()
    if not estamos_en_el_entorno():
        return correr_dentro_del_entorno()

    if not preparar_env():
        return 0

    sys.path.insert(0, str(BACKEND))
    configuracion = cargar_configuracion()

    if argumentos.desde_cero:
        from sqlalchemy.engine import make_url

        if not confirmar_borrado(make_url(configuracion.url_base_de_datos).database):
            print("Cancelado; no se borró nada.")
            return 1

    preparar_base(configuracion, argumentos.desde_cero)
    levantar_api()
    return 0


if __name__ == "__main__":
    sys.exit(main())
