"""El reintento del recomendador. Gemini es siempre falso: ninguna prueba sale a internet."""
import logging

import pytest
from google.genai import errors as errores_de_gemini
from pydantic import SecretStr

from app import ia
from app.config import obtener_configuracion
from app.esquemas import RecomendacionIA, RespuestaIA
from app.excepciones import ErrorDelProveedorIA

CLAVE_FALSA = "clave-falsa-de-prueba-123"
LIBROS = [{"id": 1, "nombre": "Pedro Páramo", "autor": "Juan Rulfo", "editorial": "FCE"}]
RECOMENDACION = RecomendacionIA(libro_id=1, motivo="Le gustó Rulfo.")


def falla_de_gemini(codigo: int, estado: str, mensaje: str = "falla", detalles: list | None = None):
    tipo = errores_de_gemini.ServerError if codigo >= 500 else errores_de_gemini.ClientError
    cuerpo = {"error": {"code": codigo, "message": mensaje, "status": estado, "details": detalles or []}}
    return tipo(codigo, cuerpo)


def cuota(periodo: str):
    """Un 429 de Gemini por la cuota por minuto ("PerMinute") o por día ("PerDay")."""
    violacion = {"quotaId": f"GenerateRequests{periodo}PerProjectPerModel-FreeTier"}
    return falla_de_gemini(429, "RESOURCE_EXHAUSTED", "You exceeded your current quota.",
                           [{"@type": "type.googleapis.com/google.rpc.QuotaFailure", "violations": [violacion]}])


class RespuestaFalsa:
    def __init__(self, parsed):
        self.parsed = parsed


BIEN = RespuestaFalsa(RespuestaIA(recomendaciones=[RECOMENDACION]))
MAL_FORMADA = RespuestaFalsa(None)  # el SDK deja parsed en None si el texto no cumple el esquema


class RelojFalso:
    """Reemplaza a time dentro de ia.py: el tiempo solo avanza cuando la prueba lo dice."""

    def __init__(self):
        self.ahora = 1000.0

    def monotonic(self):
        return self.ahora


@pytest.fixture
def gemini(monkeypatch):
    """gemini(*guion, segundos_por_intento=0) pone un Gemini falso que va respondiendo el guion.

    Cada elemento del guion es una excepción (que se lanza) o una respuesta. Devuelve un objeto con lo
    que pasó: los límites de tiempo de cada intento (en ms) y las pausas.
    """
    copia = obtener_configuracion().model_copy(update={"gemini_api_key": SecretStr(CLAVE_FALSA)})
    monkeypatch.setattr(ia, "obtener_configuracion", lambda: copia)
    reloj = RelojFalso()
    monkeypatch.setattr(ia, "time", reloj)

    class Registro:
        limites_ms: list[int] = []
        pausas: list[float] = []

    registro = Registro()
    registro.limites_ms, registro.pausas = [], []

    def pausar(segundos):
        registro.pausas.append(segundos)
        reloj.ahora += segundos

    monkeypatch.setattr(ia, "_pausar", pausar)

    def poner(*guion, segundos_por_intento=0.0):
        pendientes = list(guion)

        class ClienteFalso:
            def __init__(self, api_key, http_options):
                assert api_key == CLAVE_FALSA
                registro.limites_ms.append(http_options.timeout)
                self.models = self

            def generate_content(self, **kwargs):
                reloj.ahora += segundos_por_intento
                resultado = pendientes.pop(0)
                if isinstance(resultado, Exception):
                    raise resultado
                return resultado

        monkeypatch.setattr(ia.genai, "Client", ClienteFalso)
        return registro

    return poner


# ---------- Se reintenta una vez ----------

@pytest.mark.parametrize("falla", [
    falla_de_gemini(503, "UNAVAILABLE", "The model is overloaded."),
    falla_de_gemini(500, "INTERNAL"),
    cuota("PerMinute"),
    MAL_FORMADA,
], ids=["503", "500", "429-momentaneo", "respuesta-mal-formada"])
def test_una_falla_pasajera_y_luego_responde_se_reintenta_una_vez(gemini, falla):
    registro = gemini(falla, BIEN)

    assert ia.recomendar("algo corto", LIBROS) == [RECOMENDACION]
    assert len(registro.limites_ms) == 2
    assert registro.pausas == [ia.SEGUNDOS_DE_PAUSA]


def test_dos_fallas_pasajeras_seguidas_responden_502_sin_un_tercer_intento(gemini):
    registro = gemini(falla_de_gemini(503, "UNAVAILABLE"), falla_de_gemini(503, "UNAVAILABLE"))

    with pytest.raises(ErrorDelProveedorIA) as error:
        ia.recomendar("algo corto", LIBROS)

    assert (error.value.codigo, error.value.mensaje) == (502, ia.MENSAJE_FALLA_PROVEEDOR)
    assert len(registro.limites_ms) == 2  # el guion no tiene un tercero: si lo pidiera, fallaría


# ---------- No se reintenta ----------

@pytest.mark.parametrize("falla", [
    falla_de_gemini(400, "INVALID_ARGUMENT", "API key not valid. Please pass a valid API key.",
                    [{"@type": "type.googleapis.com/google.rpc.ErrorInfo", "reason": "API_KEY_INVALID"}]),
    falla_de_gemini(403, "PERMISSION_DENIED", "Permission denied."),
    cuota("PerDay"),
], ids=["clave-invalida", "clave-sin-permiso", "cuota-diaria-agotada"])
def test_clave_invalida_o_cuota_diaria_agotada_no_se_reintentan(gemini, falla):
    registro = gemini(falla)

    with pytest.raises(ErrorDelProveedorIA) as error:
        ia.recomendar("algo corto", LIBROS)

    assert error.value.codigo == 502
    assert len(registro.limites_ms) == 1 and registro.pausas == []


def test_si_ya_casi_no_queda_tiempo_no_se_reintenta(gemini):
    # El primer intento tardó 16 s: tras la pausa quedarían 3 s, menos que el mínimo para reintentar.
    registro = gemini(falla_de_gemini(503, "UNAVAILABLE"), BIEN, segundos_por_intento=16)

    with pytest.raises(ErrorDelProveedorIA) as error:
        ia.recomendar("algo corto", LIBROS)

    assert error.value.codigo == 502
    assert len(registro.limites_ms) == 1


def test_los_dos_intentos_juntos_no_pasan_del_tiempo_limite(gemini):
    # El primero tarda 4 s y falla; el reintento solo puede usar lo que queda de los 20 s.
    registro = gemini(falla_de_gemini(503, "UNAVAILABLE"), BIEN, segundos_por_intento=4)

    ia.recomendar("algo corto", LIBROS)

    primero, segundo = registro.limites_ms
    assert primero == ia.SEGUNDOS_LIMITE * 1000
    assert segundo == (ia.SEGUNDOS_LIMITE - 4 - ia.SEGUNDOS_DE_PAUSA) * 1000
    assert 4 + ia.SEGUNDOS_DE_PAUSA + segundo / 1000 <= ia.SEGUNDOS_LIMITE


# ---------- El registro guarda la causa, nunca la clave ----------

def test_el_registro_guarda_la_causa_de_la_falla_pero_nunca_la_clave(gemini, caplog):
    gemini(falla_de_gemini(503, "UNAVAILABLE", f"Overloaded (key={CLAVE_FALSA})"), BIEN)

    with caplog.at_level(logging.WARNING, logger="app.ia"):
        ia.recomendar("algo corto", LIBROS)

    assert "HTTP 503 UNAVAILABLE" in caplog.text and "intento 1 de 2" in caplog.text
    assert CLAVE_FALSA not in caplog.text and "***" in caplog.text


# ---------- De punta a punta: el navegador recibe 200 aunque el primer intento falle ----------

def test_post_recomendaciones_responde_200_si_gemini_falla_una_vez_y_luego_responde(
    cliente, encabezado_con_token, gemini
):
    registro = gemini(falla_de_gemini(503, "UNAVAILABLE"), BIEN)

    respuesta = cliente.post("/recomendaciones", json={"gusto": "algo de Rulfo"}, headers=encabezado_con_token)

    assert respuesta.status_code == 200
    assert [r["libro_id"] for r in respuesta.json()] == [1]
    assert len(registro.limites_ms) == 2
