"""Seguridad: la clave que firma los tokens, las contraseñas y los tokens que no sirven."""
from datetime import datetime, timedelta, timezone

import pytest
from dotenv import dotenv_values
from jose import jwt
from pydantic import SecretStr

from app.config import CLAVES_DE_EJEMPLO, CONTRASENAS_DE_EJEMPLO, RUTA_ENV, ErrorDeConfiguracion, leer_configuracion
from app.modelos import Bibliotecario
from app.seguridad import ALGORITMO, CLAVE_SECRETA, crear_token, hashear, verificar_contrasena

LIBRO = {"nombre": "Balún Canán", "autor_id": 1, "editorial_id": 1}
# Una clave válida solo para estas pruebas (no es la del .env).
CLAVE_DE_PRUEBA = "clave-solo-para-las-pruebas-de-configuracion-0123456789"


@pytest.fixture
def leer(monkeypatch):
    """leer(**variables) lee la configuración sin backend/.env y con solo las variables indicadas."""
    for variable in ("CLAVE_SECRETA", "MINUTOS_VIGENCIA", "CORREO_BIBLIOTECARIA", "CONTRASENA_BIBLIOTECARIA",
                     "GEMINI_API_KEY", "MODELO_GEMINI"):
        monkeypatch.delenv(variable, raising=False)
    base = {"url_base_de_datos": "postgresql://u:p@localhost/a", "url_base_de_pruebas": "postgresql://u:p@localhost/b",
            "correo_bibliotecaria": "maestro@inadaptados.mx", "contrasena_bibliotecaria": "una-contrasena"}

    def leer_con(**variables):
        return leer_configuracion(_env_file=None, **{**base, **variables})

    return leer_con


# ---------- La clave del JWT ----------

def test_sin_clave_secreta_no_arranca_y_explica_que_falta_y_como_generarla(leer):
    with pytest.raises(ErrorDeConfiguracion) as error:
        leer()

    mensaje = str(error.value)
    assert "CLAVE_SECRETA: falta" in mensaje
    assert "secrets.token_urlsafe" in mensaje
    assert error.value.__suppress_context__  # el error de Pydantic (que repite valores) no se muestra


@pytest.mark.parametrize("clave", CLAVES_DE_EJEMPLO)
def test_una_clave_de_ejemplo_no_arranca_aunque_sea_larga(leer, clave):
    with pytest.raises(ErrorDeConfiguracion) as error:
        leer(clave_secreta=clave)

    mensaje = str(error.value)
    assert "CLAVE_SECRETA" in mensaje
    assert clave not in mensaje  # el mensaje nunca repite la clave


def test_una_clave_corta_no_arranca_y_el_mensaje_no_la_muestra(leer):
    with pytest.raises(ErrorDeConfiguracion) as error:
        leer(clave_secreta="corta-y-secreta")

    assert "es muy corta: necesita al menos 32 caracteres" in str(error.value)
    assert "corta-y-secreta" not in str(error.value)


def test_una_clave_aleatoria_de_32_o_mas_caracteres_si_arranca(leer):
    configuracion = leer(clave_secreta=CLAVE_DE_PRUEBA)

    assert configuracion.clave_secreta.get_secret_value() == CLAVE_DE_PRUEBA


# ---------- Contraseñas ----------

def test_la_contrasena_de_ximena_se_guarda_con_bcrypt_y_no_en_texto_plano(sesion_de_prueba, credenciales_de_ximena):
    ximena = sesion_de_prueba.query(Bibliotecario).filter_by(correo=credenciales_de_ximena["username"]).one()

    assert ximena.contrasena_hash.startswith(("$2b$", "$2a$", "$2y$")) and len(ximena.contrasena_hash) == 60
    assert credenciales_de_ximena["password"] not in ximena.contrasena_hash
    assert verificar_contrasena(credenciales_de_ximena["password"], ximena.contrasena_hash)


# ---------- Tokens que no sirven: siempre 401, nunca 500 ----------

def firmar(contenido: dict, clave: str = CLAVE_SECRETA) -> str:
    return jwt.encode(contenido, clave, algorithm=ALGORITMO)


def en_una_hora() -> datetime:
    return datetime.now(timezone.utc) + timedelta(hours=1)


def tokens_que_no_sirven(correo: str) -> dict[str, str]:
    valido = crear_token(correo)
    encabezado, _, firma = valido.split(".")
    otro_contenido = firmar({"sub": "intruso@inadaptados.mx", "exp": en_una_hora()}).split(".")[1]
    return {
        "vencido": firmar({"sub": correo, "exp": datetime.now(timezone.utc) - timedelta(minutes=1)}),
        "alterado (otro contenido con la firma original)": f"{encabezado}.{otro_contenido}.{firma}",
        "firmado con otra clave": firmar({"sub": correo, "exp": en_una_hora()}, clave=CLAVE_DE_PRUEBA),
        "sin sub": firmar({"exp": en_una_hora()}),
        "con sub vacío": firmar({"sub": "", "exp": en_una_hora()}),
        "con sub que no es texto": firmar({"sub": 123, "exp": en_una_hora()}),
        "de un correo que no existe": firmar({"sub": "nadie@inadaptados.mx", "exp": en_una_hora()}),
        "que ni siquiera es un JWT": "esto-no-es-un-token",
    }


@pytest.mark.parametrize("caso", list(tokens_que_no_sirven("x@y.z")))
def test_un_token_que_no_sirve_responde_401_y_no_500(cliente, credenciales_de_ximena, caso):
    token = tokens_que_no_sirven(credenciales_de_ximena["username"])[caso]

    respuesta = cliente.post("/libros", json=LIBRO, headers={"Authorization": f"Bearer {token}"})

    assert respuesta.status_code == 401, caso
    assert respuesta.json() == {"detail": "Token inválido o vencido"}, caso


# ---------- La contraseña de ejemplo de la bibliotecaria ----------

@pytest.mark.parametrize("contrasena", [*CONTRASENAS_DE_EJEMPLO, " CAMBIA-ESTA-CONTRASENA "])
def test_la_contrasena_de_ejemplo_de_la_bibliotecaria_no_arranca_y_explica_que_hay_que_cambiarla(leer, contrasena):
    with pytest.raises(ErrorDeConfiguracion) as error:
        leer(clave_secreta=CLAVE_DE_PRUEBA, contrasena_bibliotecaria=contrasena)

    mensaje = str(error.value)
    assert "CONTRASENA_BIBLIOTECARIA: es la contraseña de ejemplo de .env.example" in mensaje
    assert "Cámbiala en backend/.env antes de iniciar" in mensaje
    assert contrasena.strip().lower() not in mensaje.lower()  # el mensaje nunca repite la contraseña
    assert error.value.__suppress_context__


def test_la_contrasena_de_env_example_es_una_de_las_que_se_rechazan():
    """Si alguien cambia la plantilla, esta prueba recuerda agregar la nueva a CONTRASENAS_DE_EJEMPLO."""
    plantilla = dotenv_values(RUTA_ENV.with_name(".env.example"))

    assert plantilla["CONTRASENA_BIBLIOTECARIA"].strip().lower() in CONTRASENAS_DE_EJEMPLO


def test_una_contrasena_propia_si_arranca(leer):
    configuracion = leer(clave_secreta=CLAVE_DE_PRUEBA, contrasena_bibliotecaria="una-contrasena-propia")

    assert configuracion.contrasena_bibliotecaria.get_secret_value() == "una-contrasena-propia"


# ---------- Las URL de las bases ----------

def test_las_urls_de_las_bases_son_secretas_y_no_salen_al_imprimir_la_configuracion(leer):
    configuracion = leer(clave_secreta=CLAVE_DE_PRUEBA)

    assert isinstance(configuracion.url_base_de_datos, SecretStr)
    assert isinstance(configuracion.url_base_de_pruebas, SecretStr)
    assert configuracion.url_base_de_datos.get_secret_value() == "postgresql://u:p@localhost/a"
    assert "u:p@" not in repr(configuracion) + str(configuracion)


# ---------- La contraseña de la bibliotecaria y el límite de bcrypt ----------

@pytest.mark.parametrize("contrasena", ["x" * 73, "ñ" * 37, "contraseña-" * 7], ids=["73-bytes", "37-enes", "con-enes"])
def test_una_contrasena_de_mas_de_72_bytes_no_arranca_y_explica_por_que(leer, contrasena):
    assert len(contrasena.encode("utf-8")) > 72

    with pytest.raises(ErrorDeConfiguracion) as error:
        leer(clave_secreta=CLAVE_DE_PRUEBA, contrasena_bibliotecaria=contrasena)

    mensaje = str(error.value)
    assert "CONTRASENA_BIBLIOTECARIA: pasa de 72 bytes, el máximo que acepta bcrypt" in mensaje
    assert "ñ o símbolo especial cuenta como 2 bytes" in mensaje
    assert contrasena not in mensaje  # el mensaje nunca repite la contraseña


def test_una_contrasena_de_72_bytes_justos_si_arranca_y_sirve_para_entrar(leer):
    contrasena = "ñ" * 36  # 72 bytes

    configuracion = leer(clave_secreta=CLAVE_DE_PRUEBA, contrasena_bibliotecaria=contrasena)

    assert verificar_contrasena(configuracion.contrasena_bibliotecaria.get_secret_value(), hashear(contrasena))
