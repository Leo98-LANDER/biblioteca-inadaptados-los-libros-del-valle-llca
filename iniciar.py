"""Arranca la Biblioteca Inadaptados en cualquier computadora con Python 3.14 y PostgreSQL.

    py iniciar.py                 prepara todo y levanta la API (en macOS y Linux: python3 iniciar.py)
    py iniciar.py --desde-cero    además borra la base de desarrollo y la vuelve a crear
    py iniciar.py --puerto 8001   usa otro puerto (por omisión, 8000)

Pasos, en orden:
  1. Crea backend/.venv si no existe e instala backend/requirements.txt si cambió.
     Luego se vuelve a ejecutar con el Python de ese entorno.
  2. Si no existe backend/.env, lo copia de backend/.env.example con una CLAVE_SECRETA
     aleatoria y se detiene para que lo revises.
  3. Revisa que el puerto esté libre; si no, explica qué pasa y sale sin tocar la base.
  4. Crea la base si no existe, aplica las migraciones y agrega los libros que falten.
  5. Levanta la API en http://127.0.0.1:<puerto> hasta que presiones Ctrl+C.

Funciona igual en Windows, macOS y Linux. Solo usa la biblioteca estándar hasta el paso 1;
lo demás se importa ya dentro del entorno.
"""
import argparse
import hashlib
import re
import secrets
import socket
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
PUERTO_POR_OMISION = 8000
VERSION_MINIMA = (3, 14)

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
    orden = "py iniciar.py" if sys.platform == "win32" else "python3 iniciar.py"
    print(
        "\nCreé backend/.env a partir de backend/.env.example, con una CLAVE_SECRETA aleatoria.\n"
        "Revísalo antes de seguir: pon la contraseña de tu PostgreSQL en URL_BASE_DE_DATOS y en\n"
        "URL_BASE_DE_PRUEBAS, elige el CORREO_BIBLIOTECARIA y cambia la CONTRASENA_BIBLIOTECARIA (con\n"
        f"la de ejemplo no arranca) y, si tienes una, pega tu GEMINI_API_KEY. Luego vuelve a correr:\n\n    {orden}\n"
    )
    return False


def cargar_configuracion():
    from app.config import ErrorDeConfiguracion, obtener_configuracion

    try:
        return obtener_configuracion()
    except ErrorDeConfiguracion as error:
        print(error)  # dice qué variable falla y por qué, sin mostrar valores
        sys.exit(1)


# --- Paso 3: el puerto -------------------------------------------------------------------------

def leer_puerto(texto: str) -> int:
    """Para argparse: un número entero de 1 a 65535."""
    try:
        puerto = int(texto)
    except ValueError:
        raise argparse.ArgumentTypeError(f"«{texto}» no es un número de puerto: usa un entero de 1 a 65535") from None
    if not 1 <= puerto <= 65535:
        raise argparse.ArgumentTypeError(f"{puerto} no es un puerto válido: usa un entero de 1 a 65535")
    return puerto


def puerto_libre(puerto: int) -> bool:
    """True si nadie escucha en ANFITRION:puerto y la API podría abrirlo."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as prueba:
        prueba.settimeout(1)
        if prueba.connect_ex((ANFITRION, puerto)) == 0:
            return False  # ya hay un programa escuchando ahí
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as prueba:
        try:
            prueba.bind((ANFITRION, puerto))  # lo mismo que hará uvicorn al arrancar
        except OSError:
            return False
    return True


def explicar_puerto_ocupado(puerto: int, desde_cero: bool) -> None:
    orden = "py iniciar.py" if sys.platform == "win32" else "python3 iniciar.py"
    otro = 8001 if puerto != 8001 else 8002
    opciones = " --desde-cero" if desde_cero else ""
    print(
        f"\nEl puerto {puerto} está ocupado: otro programa de esta computadora ya lo está usando (puede ser otra\n"
        "copia de la biblioteca que sigue encendida en otra ventana). No toqué la base de datos.\n\n"
        "Para resolverlo, elige una de estas:\n"
        "  - Si es otra copia de la biblioteca, apágala con Ctrl+C en su ventana y vuelve a correr esto.\n"
        f"  - O usa otro puerto:  {orden}{opciones} --puerto {otro}\n"
    )


# --- Paso 4: la base de datos ------------------------------------------------------------------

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

    url = configuracion.url_base_de_datos.get_secret_value()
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


# --- Paso 5: la API ----------------------------------------------------------------------------

def levantar_api(puerto: int) -> None:
    import uvicorn

    from app.api import app

    direccion = f"http://{ANFITRION}:{puerto}"
    print(
        f"\nEl sitio está en    {direccion}\n"
        f"La API responde en  {direccion}/salud\n"
        f"Documentación:      {direccion}/docs\n"
        f"Documentación alt.: {direccion}/redoc\n"
        "Presiona Ctrl+C para apagarla.\n",
        flush=True,
    )
    try:
        uvicorn.run(app, host=ANFITRION, port=puerto)
    except KeyboardInterrupt:
        pass
    print("API apagada.")


class FormatoEnEspanol(argparse.HelpFormatter):
    def add_usage(self, usage, actions, groups, prefix=None):
        return super().add_usage(usage, actions, groups, prefix="uso: ")


class AnalizadorEnEspanol(argparse.ArgumentParser):
    """argparse escribe sus errores en inglés: aquí salen en español."""

    TRADUCCIONES = (("unrecognized arguments", "opciones desconocidas"), ("expected one argument", "falta su valor"),
                    ("argument ", "la opción "), ("invalid choice", "valor no válido"))

    def error(self, mensaje):
        for ingles, espanol in self.TRADUCCIONES:
            mensaje = mensaje.replace(ingles, espanol)
        self.print_usage(sys.stderr)
        self.exit(2, f"{self.prog}: error: {mensaje}\n")


def leer_argumentos(argumentos: list[str] | None = None) -> argparse.Namespace:
    analizador = AnalizadorEnEspanol(description="Prepara y levanta la API de la Biblioteca Inadaptados.",
                                     formatter_class=FormatoEnEspanol, add_help=False)
    analizador._optionals.title = "opciones"
    analizador.add_argument("-h", "--help", action="help", help="muestra esta ayuda y sale")
    analizador.add_argument("--desde-cero", action="store_true",
                            help="borra la base de desarrollo y la vuelve a crear (pide confirmación)")
    analizador.add_argument("--puerto", type=leer_puerto, default=PUERTO_POR_OMISION,
                            help=f"puerto de la API, de 1 a 65535 (por omisión, {PUERTO_POR_OMISION})")
    return analizador.parse_args(argumentos)


def main(argumentos: list[str] | None = None) -> int:
    argumentos = leer_argumentos(argumentos)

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

    # Antes de borrar o crear nada: si la API no va a poder arrancar, la base no se toca.
    if not puerto_libre(argumentos.puerto):
        explicar_puerto_ocupado(argumentos.puerto, argumentos.desde_cero)
        return 1

    if argumentos.desde_cero:
        from sqlalchemy.engine import make_url

        if not confirmar_borrado(make_url(configuracion.url_base_de_datos.get_secret_value()).database):
            print("Cancelado; no se borró nada.")
            return 1

    preparar_base(configuracion, argumentos.desde_cero)
    levantar_api(argumentos.puerto)
    return 0


if __name__ == "__main__":
    sys.exit(main())
