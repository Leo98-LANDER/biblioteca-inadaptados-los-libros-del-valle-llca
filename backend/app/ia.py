"""El recomendador del mostrador: le pregunta a Gemini qué libros del catálogo recomendar.

Usa el SDK oficial google-genai (from google import genai). Ningún error de la librería sale de
este módulo: todos se convierten en ErrorDelProveedorIA con el código HTTP que le toca.
"""
import json
import logging
import time

import httpx2
from google import genai
from google.genai import errors, types
from pydantic import ValidationError

from app.config import obtener_configuracion
from app.esquemas import RecomendacionIA, RespuestaIA
from app.excepciones import ErrorDelProveedorIA

SEGUNDOS_LIMITE = 20  # los dos intentos juntos
MAXIMO_RECOMENDACIONES = 3
INTENTOS = 2  # el primero y, si la falla es pasajera, un reintento
SEGUNDOS_DE_PAUSA = 1.0
SEGUNDOS_MINIMOS_PARA_REINTENTAR = 5  # si queda menos tiempo que esto, no vale la pena reintentar
# 429 = exceso momentáneo de peticiones; 500 y 503 = falla o saturación del lado de Gemini.
CODIGOS_PASAJEROS = {429, 500, 503}

registro = logging.getLogger(__name__)
_pausar = time.sleep  # aparte, para que las pruebas no esperen de verdad

MENSAJE_SIN_KEY = "El recomendador no está configurado: falta GEMINI_API_KEY en backend/.env"
MENSAJE_TIEMPO_AGOTADO = "Gemini tardó demasiado en responder. Inténtalo otra vez."
MENSAJE_FALLA_PROVEEDOR = "Gemini no pudo generar la recomendación. Inténtalo más tarde."

INSTRUCCIONES = f"""Eres la bibliotecaria de la Biblioteca Inadaptados y atiendes el mostrador.
Recomienda hasta {MAXIMO_RECOMENDACIONES} libros para el lector, elegidos SOLO del catálogo que te doy.
Reglas:
- Usa únicamente libro_id que aparezcan en el catálogo. Nunca inventes libros.
- Si nada del catálogo le queda al lector, devuelve una lista vacía.
- Para cada libro escribe un motivo: una sola frase en español, dirigida a la bibliotecaria,
  que explique por qué le puede gustar a este lector.
- No repitas libros."""


def recomendar(gusto: str, libros: list[dict]) -> list[RecomendacionIA]:
    """Pide a Gemini hasta 3 recomendaciones para `gusto` entre `libros`.

    `libros` es una lista de dicts con id, nombre, autor y editorial. Lo que devuelve sale tal cual
    del modelo: quien llama tiene que descartar los libro_id que no existan.

    Si Gemini falla por algo pasajero (429 momentáneo, 500, 503 o una respuesta que no cumple el
    esquema), se reintenta una sola vez tras una pausa corta. Los dos intentos juntos nunca pasan de
    SEGUNDOS_LIMITE. Una clave inválida, la cuota diaria agotada o el tiempo agotado no se reintentan.
    """
    configuracion = obtener_configuracion()
    clave = configuracion.gemini_api_key.get_secret_value().strip() if configuracion.gemini_api_key else ""
    if not clave:
        raise ErrorDelProveedorIA(503, MENSAJE_SIN_KEY)

    contenido = (
        f"Catálogo (JSON):\n{json.dumps(libros, ensure_ascii=False)}\n\n"
        f"Lo que busca el lector, en palabras de la bibliotecaria:\n{gusto}"
    )
    limite = time.monotonic() + SEGUNDOS_LIMITE
    for intento in range(1, INTENTOS + 1):
        try:
            return _pedir_a_gemini(clave, configuracion.modelo_gemini, contenido, limite - time.monotonic())
        except _FallaPasajera as falla:
            registro.warning("Gemini falló (intento %d de %d): %s", intento, INTENTOS, _sin_clave(str(falla), clave))
            queda = limite - time.monotonic() - SEGUNDOS_DE_PAUSA
            if intento == INTENTOS or queda < SEGUNDOS_MINIMOS_PARA_REINTENTAR:
                raise ErrorDelProveedorIA(502, MENSAJE_FALLA_PROVEEDOR) from None
            _pausar(SEGUNDOS_DE_PAUSA)
        except ErrorDelProveedorIA as error:
            causa = error.__cause__
            registro.warning("Gemini falló sin reintento (%s): %s", error.codigo,
                             _sin_clave(_describir(causa) if causa else error.mensaje, clave))
            raise
    raise AssertionError("no se llega aquí")  # pragma: no cover


class _FallaPasajera(Exception):
    """Una falla de Gemini que vale la pena reintentar. Su texto es la causa, para el registro."""


def _pedir_a_gemini(clave: str, modelo: str, contenido: str, segundos: float) -> list[RecomendacionIA]:
    """Un solo intento, con `segundos` como límite. Lanza _FallaPasajera o ErrorDelProveedorIA."""
    try:
        cliente = genai.Client(
            api_key=clave,
            http_options=types.HttpOptions(
                timeout=max(int(segundos * 1000), 1),  # el SDK lo pide en milisegundos
                retry_options=types.HttpRetryOptions(attempts=1),  # los reintentos los decide recomendar()
            ),
        )
        respuesta = cliente.models.generate_content(
            model=modelo,
            contents=contenido,
            config=types.GenerateContentConfig(
                system_instruction=INSTRUCCIONES,
                response_mime_type="application/json",
                response_schema=RespuestaIA,
            ),
        )
    except (httpx2.TimeoutException, TimeoutError) as error:
        raise ErrorDelProveedorIA(504, MENSAJE_TIEMPO_AGOTADO) from error
    except errors.APIError as error:
        if error.code in CODIGOS_PASAJEROS and not _es_cuota_diaria(error):
            raise _FallaPasajera(_describir(error)) from error
        codigo = 504 if error.code == 504 else 502
        mensaje = MENSAJE_TIEMPO_AGOTADO if codigo == 504 else MENSAJE_FALLA_PROVEEDOR
        raise ErrorDelProveedorIA(codigo, mensaje) from error
    except (ValidationError, json.JSONDecodeError) as error:  # el texto no cumple el esquema
        raise _FallaPasajera(f"respuesta mal formada ({type(error).__name__})") from error
    except Exception as error:  # red, SDK o lo que sea: nunca se deja escapar
        raise ErrorDelProveedorIA(502, MENSAJE_FALLA_PROVEEDOR) from error

    # Si el texto no cumple el esquema, el SDK deja parsed en None.
    if not isinstance(respuesta.parsed, RespuestaIA):
        raise _FallaPasajera("respuesta mal formada (no cumple el esquema)")
    return respuesta.parsed.recomendaciones


def _es_cuota_diaria(error: errors.APIError) -> bool:
    """Un 429 por la cuota del día (no por un exceso momentáneo): reintentar no sirve hasta mañana."""
    return error.code == 429 and "PerDay" in json.dumps(error.details, default=str)


def _describir(error: BaseException) -> str:
    if isinstance(error, errors.APIError):
        return f"HTTP {error.code} {error.status}: {(error.message or '')[:200]}"
    return f"{type(error).__name__}: {str(error)[:200]}"


def _sin_clave(texto: str, clave: str) -> str:
    """El registro nunca lleva la clave, aunque Gemini la repitiera en su mensaje."""
    return texto.replace(clave, "***") if clave else texto
