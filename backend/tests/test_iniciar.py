"""iniciar.py sin tocar ninguna base: todo lo que hablaría con PostgreSQL se cambia por algo falso que solo anota."""
import importlib.util
import socket
from pathlib import Path
from types import SimpleNamespace

import pytest
import uvicorn
from pydantic import SecretStr

from app import basedatos

RUTA_INICIAR = Path(__file__).resolve().parents[2] / "iniciar.py"
_especificacion = importlib.util.spec_from_file_location("iniciar", RUTA_INICIAR)
iniciar = importlib.util.module_from_spec(_especificacion)
_especificacion.loader.exec_module(iniciar)

# Una URL que no lleva a ninguna base: si algo intentara conectarse, fallaría en vez de tocar datos.
URL_FALSA = "postgresql+psycopg2://nadie@127.0.0.1:1/base_que_no_existe"


@pytest.fixture
def intentos(monkeypatch):
    """Deja main() listo para correr sin entorno, sin .env y sin base. Devuelve la lista de lo que se intentó."""
    anotados = []
    monkeypatch.setattr(iniciar, "preparar_entorno", lambda: None)
    monkeypatch.setattr(iniciar, "estamos_en_el_entorno", lambda: True)
    monkeypatch.setattr(iniciar, "preparar_env", lambda: True)
    monkeypatch.setattr(iniciar, "cargar_configuracion",
                        lambda: SimpleNamespace(url_base_de_datos=SecretStr(URL_FALSA)))
    monkeypatch.setattr(iniciar, "levantar_api", lambda puerto: anotados.append(("levantar_api", puerto)))

    def preguntar(texto=""):
        anotados.append(("preguntó", texto))
        return "si"  # si llegara a preguntar, diría que sí: así se notaría si borra

    monkeypatch.setattr("builtins.input", preguntar)
    return anotados


@pytest.fixture
def puerto_ocupado():
    """Un puerto en el que de verdad hay alguien escuchando."""
    with socket.socket() as servidor:
        servidor.bind(("127.0.0.1", 0))
        servidor.listen()
        yield servidor.getsockname()[1]


@pytest.fixture
def puerto_desocupado():
    with socket.socket() as prueba:
        prueba.bind(("127.0.0.1", 0))
        return prueba.getsockname()[1]


# ---------- Puerto ocupado ----------

def test_con_el_puerto_ocupado_y_desde_cero_no_pregunta_ni_borra_la_base(intentos, puerto_ocupado, monkeypatch, capsys):
    # preparar_base es la real: si se llegara a llamar, intentaría borrar con estas funciones, que solo anotan.
    monkeypatch.setattr(basedatos, "borrar_base", lambda url: intentos.append(("borrar_base", url)))

    def crear(url):
        intentos.append(("crear_base", url))
        raise RuntimeError("la prueba se detiene aquí: no debió llegar")

    monkeypatch.setattr(basedatos, "crear_base_si_no_existe", crear)

    codigo = iniciar.main(["--desde-cero", "--puerto", str(puerto_ocupado)])

    assert codigo == 1
    assert intentos == []  # ni preguntó, ni borró, ni creó, ni levantó la API
    salida = capsys.readouterr().out
    assert f"El puerto {puerto_ocupado} está ocupado" in salida
    assert "No toqué la base de datos" in salida
    assert "--desde-cero --puerto" in salida  # cómo resolverlo, con la misma opción
    assert "http://" not in salida  # no imprime la dirección del sitio


def test_puerto_libre_distingue_un_puerto_ocupado_de_uno_libre(puerto_ocupado, puerto_desocupado):
    assert iniciar.puerto_libre(puerto_ocupado) is False
    assert iniciar.puerto_libre(puerto_desocupado) is True


# ---------- --puerto ----------

def test_sin_puerto_usa_el_8000():
    assert iniciar.leer_argumentos([]).puerto == 8000


@pytest.mark.parametrize("puerto", ["1", "8001", "65535"])
def test_puerto_acepta_de_1_a_65535(puerto):
    assert iniciar.leer_argumentos(["--puerto", puerto]).puerto == int(puerto)


@pytest.mark.parametrize("puerto", ["0", "65536", "-1", "abc", "80.5"])
def test_puerto_fuera_de_rango_o_que_no_es_numero_sale_con_un_error_en_espanol(puerto, capsys):
    with pytest.raises(SystemExit) as salida:
        iniciar.leer_argumentos(["--puerto", puerto])

    assert salida.value.code == 2
    error = capsys.readouterr().err
    assert "la opción --puerto:" in error and "usa un entero de 1 a 65535" in error


def test_con_puerto_libre_levanta_la_api_en_el_puerto_elegido(intentos, puerto_desocupado, monkeypatch):
    monkeypatch.setattr(iniciar, "preparar_base", lambda configuracion, desde_cero: intentos.append(("preparar_base", desde_cero)))

    assert iniciar.main(["--puerto", str(puerto_desocupado)]) == 0
    assert intentos == [("preparar_base", False), ("levantar_api", puerto_desocupado)]


def test_las_direcciones_que_imprime_usan_el_puerto_elegido(monkeypatch, capsys):
    arrancado = {}
    monkeypatch.setattr(uvicorn, "run", lambda app, host, port: arrancado.update(host=host, port=port))

    iniciar.levantar_api(8123)

    salida = capsys.readouterr().out
    assert arrancado == {"host": "127.0.0.1", "port": 8123}
    for ruta in ("", "/salud", "/docs", "/redoc"):
        assert f"http://127.0.0.1:8123{ruta}" in salida
    assert ":8000" not in salida


# ---------- La confirmación ----------

@pytest.mark.parametrize("respuesta", ["si", "sí", "SI", "Sí", "  si  ", "\ufeffsi"])
def test_la_confirmacion_acepta_si_y_si_con_acento(respuesta, monkeypatch):
    monkeypatch.setattr("builtins.input", lambda texto="": respuesta)

    assert iniciar.confirmar_borrado("base_de_prueba") is True


@pytest.mark.parametrize("respuesta", ["no", "", "s", "yes", "sii", "si, bórrala", "1"])
def test_la_confirmacion_cancela_con_cualquier_otra_cosa(respuesta, monkeypatch):
    monkeypatch.setattr("builtins.input", lambda texto="": respuesta)

    assert iniciar.confirmar_borrado("base_de_prueba") is False


def test_la_confirmacion_cancela_si_no_hay_respuesta(monkeypatch):
    def sin_entrada(texto=""):
        raise EOFError

    monkeypatch.setattr("builtins.input", sin_entrada)

    assert iniciar.confirmar_borrado("base_de_prueba") is False


@pytest.mark.parametrize("respuesta, borra", [("sí", True), ("no", False)])
def test_desde_cero_solo_prepara_la_base_si_confirman(intentos, puerto_desocupado, monkeypatch, respuesta, borra):
    monkeypatch.setattr("builtins.input", lambda texto="": respuesta)
    monkeypatch.setattr(iniciar, "preparar_base", lambda configuracion, desde_cero: intentos.append(("preparar_base", desde_cero)))

    codigo = iniciar.main(["--desde-cero", "--puerto", str(puerto_desocupado)])

    if borra:
        assert codigo == 0
        assert intentos == [("preparar_base", True), ("levantar_api", puerto_desocupado)]
    else:
        assert codigo == 1
        assert intentos == []


# ---------- La primera vez: el .env ----------

def test_la_primera_vez_crea_el_env_con_una_clave_aleatoria_y_dice_que_volver_a_correr(tmp_path, monkeypatch, capsys):
    env = tmp_path / ".env"
    monkeypatch.setattr(iniciar, "ARCHIVO_ENV", env)  # el .env de verdad no se toca

    assert iniciar.preparar_env() is False

    contenido = env.read_text(encoding="utf-8")
    clave = next(linea.split("=", 1)[1] for linea in contenido.splitlines() if linea.startswith("CLAVE_SECRETA="))
    assert len(clave) >= 32 and clave not in iniciar.ARCHIVO_ENV_EJEMPLO.read_text(encoding="utf-8")
    salida = capsys.readouterr().out
    assert "Luego vuelve a correr:" in salida
    assert ("py iniciar.py" if iniciar.sys.platform == "win32" else "python3 iniciar.py") in salida
    assert "{" not in salida  # ningún marcador sin llenar, como el {orden} de antes

    assert iniciar.preparar_env() is True  # la segunda vez ya existe y no lo cambia
    assert env.read_text(encoding="utf-8") == contenido
