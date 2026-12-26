"""frontend/lecturas.js: los enlaces de «Leer gratis» apuntan a libros que de verdad están en el catálogo."""
import re
from pathlib import Path

from semilla import cargar_catalogo_clasico

RUTA_LECTURAS = Path(__file__).resolve().parents[2] / "frontend" / "lecturas.js"
SITIOS_PERMITIDOS = ("https://www.gutenberg.org/", "https://es.wikisource.org/", "https://www.cervantesvirtual.com/")


def entradas_de_lecturas() -> dict[str, str]:
    """{"nombre|autor": lo que va después de los dos puntos}, leído del objeto ENLACES de lecturas.js."""
    texto = RUTA_LECTURAS.read_text(encoding="utf-8")
    enlaces = texto[texto.index("const ENLACES"):texto.index("};", texto.index("const ENLACES"))]
    return dict(re.findall(r'^\s*"([^"|]+\|[^"]+)":\s*(.+?),?$', enlaces, re.M))


def test_lecturas_js_tiene_los_18_enlaces():
    # Si cambia la forma del archivo y no se lee ninguna clave, las demás pruebas pasarían sin revisar nada.
    assert len(entradas_de_lecturas()) == 18


def test_cada_clave_de_lecturas_es_un_libro_del_catalogo():
    catalogo = {f"{libro['nombre']}|{libro['autor']}" for libro in cargar_catalogo_clasico()}

    faltan = sorted(set(entradas_de_lecturas()) - catalogo)

    assert faltan == [], f"Estas claves de lecturas.js no están en el catálogo: {faltan}"


def test_los_enlaces_de_lecturas_solo_van_a_sitios_autorizados():
    texto = RUTA_LECTURAS.read_text(encoding="utf-8")
    direcciones = re.findall(r'https?://[^"`$]+', texto)

    assert direcciones
    assert all(direccion.startswith(SITIOS_PERMITIDOS) for direccion in direcciones), direcciones
