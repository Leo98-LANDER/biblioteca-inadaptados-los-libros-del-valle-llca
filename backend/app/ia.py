"""El recomendador del mostrador: le pregunta a Gemini qué libros del catálogo recomendar.

Usa el SDK oficial google-genai (from google import genai). Ningún error de la librería sale de
este módulo: todos se convierten en ErrorDelProveedorIA con el código HTTP que le toca.
"""
import json

import httpx2
from google import genai
from google.genai import errors, types

from app.config import obtener_configuracion
from app.esquemas import RecomendacionIA, RespuestaIA
from app.excepciones import ErrorDelProveedorIA

SEGUNDOS_LIMITE = 20
MAXIMO_RECOMENDACIONES = 3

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
    """
    configuracion = obtener_configuracion()
    clave = configuracion.gemini_api_key.get_secret_value().strip() if configuracion.gemini_api_key else ""
    if not clave:
        raise ErrorDelProveedorIA(503, MENSAJE_SIN_KEY)

    contenido = (
        f"Catálogo (JSON):\n{json.dumps(libros, ensure_ascii=False)}\n\n"
        f"Lo que busca el lector, en palabras de la bibliotecaria:\n{gusto}"
    )
    try:
        cliente = genai.Client(
            api_key=clave,
            http_options=types.HttpOptions(
                timeout=SEGUNDOS_LIMITE * 1000,  # el SDK lo pide en milisegundos
                retry_options=types.HttpRetryOptions(attempts=1),  # sin reintentos: el límite es real
            ),
        )
        respuesta = cliente.models.generate_content(
            model=configuracion.modelo_gemini,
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
        codigo = 504 if error.code == 504 else 502
        mensaje = MENSAJE_TIEMPO_AGOTADO if codigo == 504 else MENSAJE_FALLA_PROVEEDOR
        raise ErrorDelProveedorIA(codigo, mensaje) from error
    except Exception as error:  # red, SDK o lo que sea: nunca se deja escapar
        raise ErrorDelProveedorIA(502, MENSAJE_FALLA_PROVEEDOR) from error

    # Si el texto no cumple el esquema, el SDK deja parsed en None.
    if not isinstance(respuesta.parsed, RespuestaIA):
        raise ErrorDelProveedorIA(502, MENSAJE_FALLA_PROVEEDOR)
    return respuesta.parsed.recomendaciones
