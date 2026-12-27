"""Lectores, préstamos, devoluciones, insignias y sagas (app/prestamos.py y app/rutas_prestamos.py).

Casi todas usan la sesión que se deshace al terminar. Las de peticiones simultáneas necesitan conexiones de verdad,
cada una con su transacción: guardan datos en la base de pruebas y los borran al final.
"""
import os
import subprocess
import sys
import threading
from datetime import date, timedelta
from pathlib import Path
from typing import get_args

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, delete, event, inspect, select
from sqlalchemy.engine import make_url

from app import prestamos
from app.api import app
from app.basedatos import Sesion, borrar_base, crear_base_si_no_existe, motor
from app.catalogo import NIVELES_DE_LECTURA
from app.config import obtener_configuracion
from app.esquemas import MAXIMO_SKIP, Grado
from app.modelos import GRADOS, Libro, Prestamo, Usuario
from app.prestamos import MENSAJE_MAXIMO

RAIZ_BACKEND = Path(__file__).resolve().parent.parent

HOY = date.today()
LECTOR = {"nombre": "Ángela Núñez", "edad": 15, "direccion": "Calle del Río 4", "grado": "Secundaria"}


def dias(n: int) -> date:
    return HOY + timedelta(days=n)


def libros_sin_saga(sesion, cuantos: int) -> list[Libro]:
    """Libros sembrados, sin saga, para que una saga real del catálogo no cambie lo que se espera."""
    libros = sesion.query(Libro).order_by(Libro.id).limit(cuantos).all()
    for libro in libros:
        libro.saga = libro.numero_en_saga = None
    sesion.flush()
    return libros


def poner_saga(sesion, nombre: str, libros: list[Libro]) -> None:
    for numero, libro in enumerate(libros, start=1):
        libro.saga, libro.numero_en_saga = nombre, numero
    sesion.flush()


@pytest.fixture
def alta(cliente, encabezado_con_token):
    """alta(**cambios) da de alta un lector por la API y devuelve su id."""
    def dar_de_alta(**cambios):
        respuesta = cliente.post("/lectores", json={**LECTOR, **cambios}, headers=encabezado_con_token)
        assert respuesta.status_code == 201, respuesta.text
        return respuesta.json()["id"]
    return dar_de_alta


def anotar(sesion, lector_id, libro, inicio, entrega, devolucion=None) -> Prestamo:
    """Un préstamo con fechas a la medida (las rutas siempre usan hoy y 14 días)."""
    prestamo = Prestamo(usuario_id=lector_id, libro_id=libro.id, fecha_inicio=inicio, fecha_entrega=entrega,
                        fecha_devolucion=devolucion)
    sesion.add(prestamo)
    sesion.flush()
    return prestamo


# ---------- Constantes y cálculos ----------

def test_las_reglas_viven_en_constantes():
    assert prestamos.MAXIMO_LIBROS_SIN_DEVOLVER == 2
    assert prestamos.DIAS_DE_PRESTAMO == 14
    assert prestamos.DIAS_PARA_AVISAR == 3
    assert prestamos.LIBROS_PARA_SER_FRECUENTE == 5


def test_los_grados_son_los_niveles_de_lectura_del_catalogo():
    assert GRADOS == NIVELES_DE_LECTURA == get_args(Grado)


@pytest.mark.parametrize("leidos, insignias, siguiente", [
    (0, [], {"nombre": "Primer paso", "faltan": 1}),
    (1, ["Primer paso"], {"nombre": "Viajero de la Comarca", "faltan": 4}),
    (4, ["Primer paso"], {"nombre": "Viajero de la Comarca", "faltan": 1}),
    (5, ["Primer paso", "Viajero de la Comarca"], {"nombre": "Montaraz", "faltan": 5}),
    (10, ["Primer paso", "Viajero de la Comarca", "Montaraz"], {"nombre": "Poseedor del conocimiento", "faltan": 10}),
    (19, ["Primer paso", "Viajero de la Comarca", "Montaraz"], {"nombre": "Poseedor del conocimiento", "faltan": 1}),
    (20, ["Primer paso", "Viajero de la Comarca", "Montaraz", "Poseedor del conocimiento"], None),
    (35, ["Primer paso", "Viajero de la Comarca", "Montaraz", "Poseedor del conocimiento"], None),
])
def test_insignias_por_libros_leidos(leidos, insignias, siguiente):
    assert prestamos.insignias_por_libros(leidos) == insignias
    assert prestamos.siguiente_insignia(leidos) == siguiente
    assert prestamos.es_lector_frecuente(leidos) == (leidos >= 5)


@pytest.mark.parametrize("entrega, vencido, dias_restantes, por_vencer", [
    (-1, True, -1, False),
    (0, False, 0, True),
    (3, False, 3, True),
    (4, False, 4, False),
    (14, False, 14, False),
])
def test_plazo_de_un_prestamo_activo(entrega, vencido, dias_restantes, por_vencer):
    assert prestamos.estado_del_plazo(dias(entrega), None, HOY) == {
        "vencido": vencido, "dias_restantes": dias_restantes, "por_vencer": por_vencer,
    }


def test_un_prestamo_devuelto_no_esta_vencido_ni_por_vencer():
    assert prestamos.estado_del_plazo(dias(-30), dias(-1), HOY) == {
        "vencido": False, "dias_restantes": None, "por_vencer": False,
    }


# ---------- Todas las rutas piden sesión ----------

@pytest.mark.parametrize("metodo, ruta", [
    ("get", "/lectores"), ("post", "/lectores"), ("get", "/lectores/1"), ("put", "/lectores/1"),
    ("post", "/prestamos"), ("post", "/prestamos/1/devolucion"), ("get", "/prestamos"),
])
def test_las_rutas_de_lectores_y_prestamos_sin_token_responden_401(cliente, metodo, ruta):
    # El cuerpo inválido no importa: el gafete se revisa antes.
    respuesta = cliente.request(metodo, ruta, json={})

    assert respuesta.status_code == 401
    assert respuesta.json() == {"detail": "Falta el token: inicia sesión en /login"}


# ---------- Lectores ----------

def test_alta_de_lector_responde_201_con_su_id(cliente, encabezado_con_token):
    respuesta = cliente.post("/lectores", json=LECTOR, headers=encabezado_con_token)

    assert respuesta.status_code == 201
    cuerpo = respuesta.json()
    assert cuerpo["id"] >= 1
    assert {campo: cuerpo[campo] for campo in LECTOR} == LECTOR


def test_el_grado_es_opcional(cliente, encabezado_con_token):
    sin_grado = {campo: valor for campo, valor in LECTOR.items() if campo != "grado"}

    respuesta = cliente.post("/lectores", json=sin_grado, headers=encabezado_con_token)

    assert respuesta.status_code == 201
    assert respuesta.json()["grado"] is None


@pytest.mark.parametrize("cambio, campo", [
    ({"grado": "Kínder"}, "grado"),
    ({"nombre": "   "}, "nombre"),
    ({"nombre": ""}, "nombre"),
    ({"direccion": "  "}, "direccion"),
    ({"edad": 0}, "edad"),
    ({"nombre": "x" * 101}, "nombre"),
])
def test_alta_con_datos_invalidos_responde_422(cliente, encabezado_con_token, cambio, campo):
    respuesta = cliente.post("/lectores", json={**LECTOR, **cambio}, headers=encabezado_con_token)

    assert respuesta.status_code == 422
    assert respuesta.json()["detail"][0]["loc"] == ["body", campo]


def test_editar_lector_reemplaza_sus_datos(cliente, encabezado_con_token, alta):
    lector_id = alta()
    nuevos = {"nombre": "Ángela Núñez Ríos", "edad": 16, "direccion": "Av. Juárez 10", "grado": "Preparatoria"}

    respuesta = cliente.put(f"/lectores/{lector_id}", json=nuevos, headers=encabezado_con_token)

    assert respuesta.status_code == 200
    assert respuesta.json() == {"id": lector_id, **nuevos}
    assert cliente.get(f"/lectores/{lector_id}", headers=encabezado_con_token).json()["nombre"] == "Ángela Núñez Ríos"


def test_editar_o_ver_un_lector_que_no_existe_responde_404(cliente, encabezado_con_token):
    editar = cliente.put("/lectores/999999", json=LECTOR, headers=encabezado_con_token)
    ver = cliente.get("/lectores/999999", headers=encabezado_con_token)

    assert editar.status_code == ver.status_code == 404
    assert editar.json() == ver.json() == {"detail": "No existe un lector con id 999999"}


def test_buscar_lectores_sin_mayusculas_ni_acentos_con_total_y_paginacion(cliente, encabezado_con_token, alta):
    alta(nombre="Ángela Núñez Zapata")
    alta(nombre="ANGELA Pérez Zapata")
    alta(nombre="Pedro Gómez Zapata")

    zapata = cliente.get("/lectores", params={"nombre": "ZÁPATA"}, headers=encabezado_con_token)
    angela = cliente.get("/lectores", params={"nombre": "angela", "limit": 1}, headers=encabezado_con_token)
    segunda = cliente.get("/lectores", params={"nombre": "angela", "limit": 1, "skip": 1}, headers=encabezado_con_token)
    nunez = cliente.get("/lectores", params={"nombre": "nunez"}, headers=encabezado_con_token)

    assert zapata.headers["X-Total-Lectores"] == "3" and len(zapata.json()) == 3
    assert angela.headers["X-Total-Lectores"] == "2" and len(angela.json()) == 1
    assert {angela.json()[0]["nombre"], segunda.json()[0]["nombre"]} == {"Ángela Núñez Zapata", "ANGELA Pérez Zapata"}
    assert [lector["nombre"] for lector in nunez.json()] == ["Ángela Núñez Zapata"]


def test_buscar_lectores_trae_prestamos_activos_y_si_es_frecuente(cliente, encabezado_con_token, alta, sesion_de_prueba):
    frecuente, nuevo = alta(nombre="Frecuente Zapata"), alta(nombre="Nuevo Zapata")
    libros = libros_sin_saga(sesion_de_prueba, 7)
    # Cinco libros distintos devueltos (uno, dos veces) y uno que todavía tiene.
    for libro in libros[:5]:
        anotar(sesion_de_prueba, frecuente, libro, dias(-30), dias(-16), dias(-20))
    anotar(sesion_de_prueba, frecuente, libros[0], dias(-10), dias(4), dias(-2))
    anotar(sesion_de_prueba, frecuente, libros[5], HOY, dias(14))
    # Cuatro devoluciones del mismo libro siguen siendo un solo libro leído.
    for _ in range(4):
        anotar(sesion_de_prueba, nuevo, libros[6], dias(-30), dias(-16), dias(-20))

    lista = cliente.get("/lectores", params={"nombre": "zapata"}, headers=encabezado_con_token).json()

    por_nombre = {lector["nombre"]: lector for lector in lista}
    assert por_nombre["Frecuente Zapata"]["prestamos_activos"] == 1
    assert por_nombre["Frecuente Zapata"]["lector_frecuente"] is True
    assert por_nombre["Nuevo Zapata"]["prestamos_activos"] == 0
    assert por_nombre["Nuevo Zapata"]["lector_frecuente"] is False


@pytest.mark.parametrize("ruta", ["/lectores", "/prestamos", "/libros"])
def test_las_listas_no_hacen_una_consulta_por_cada_fila(cliente, encabezado_con_token, alta, sesion_de_prueba, ruta):
    libros = libros_sin_saga(sesion_de_prueba, 12)
    poner_saga(sesion_de_prueba, "Saga de prueba", libros[:4])

    def consultas_para(cuantos: int) -> int:
        lectores = [alta(nombre=f"Lector {cuantos}-{n} Zapata") for n in range(cuantos)]
        for n, lector_id in enumerate(lectores):
            anotar(sesion_de_prueba, lector_id, libros[n + (6 if cuantos == 6 else 0)], HOY, dias(5 + n))
        contadas = []
        escuchar = lambda *argumentos: contadas.append(1)  # noqa: E731
        event.listen(motor, "before_cursor_execute", escuchar)
        try:
            respuesta = cliente.get(ruta, params={"limit": 100}, headers=encabezado_con_token)
        finally:
            event.remove(motor, "before_cursor_execute", escuchar)
        assert respuesta.status_code == 200
        return len(contadas)

    # Con el doble de filas, el mismo número de consultas.
    assert consultas_para(3) == consultas_para(6)


# ---------- Préstamos ----------

def test_prestar_registra_14_dias_y_trae_los_nombres(cliente, encabezado_con_token, alta, sesion_de_prueba):
    lector_id = alta()
    libro = libros_sin_saga(sesion_de_prueba, 1)[0]

    respuesta = cliente.post("/prestamos", json={"lector_id": lector_id, "libro_id": libro.id},
                             headers=encabezado_con_token)

    assert respuesta.status_code == 201
    cuerpo = respuesta.json()
    assert cuerpo == {
        "id": cuerpo["id"], "libro_id": libro.id, "libro_nombre": libro.nombre,
        "lector_id": lector_id, "lector_nombre": LECTOR["nombre"],
        "fecha_inicio": HOY.isoformat(), "fecha_entrega": dias(14).isoformat(), "fecha_devolucion": None,
        "vencido": False, "dias_restantes": 14, "por_vencer": False, "siguiente_de_la_saga": None,
    }


def test_prestar_no_recibe_fecha_de_entrega(cliente, encabezado_con_token, alta):
    lector_id = alta()

    respuesta = cliente.post("/prestamos", json={"lector_id": lector_id, "libro_id": 1, "fecha_entrega": "2030-01-01"},
                             headers=encabezado_con_token)

    assert respuesta.status_code == 422
    assert respuesta.json()["detail"][0]["type"] == "extra_forbidden"
    assert respuesta.json()["detail"][0]["loc"] == ["body", "fecha_entrega"]


def test_prestar_a_un_lector_o_un_libro_que_no_existe_responde_404(cliente, encabezado_con_token, alta):
    lector_id = alta()

    sin_lector = cliente.post("/prestamos", json={"lector_id": 999999, "libro_id": 1}, headers=encabezado_con_token)
    sin_libro = cliente.post("/prestamos", json={"lector_id": lector_id, "libro_id": 999999},
                             headers=encabezado_con_token)

    assert sin_lector.status_code == sin_libro.status_code == 404
    assert sin_lector.json() == {"detail": "No existe un lector con id 999999"}
    assert sin_libro.json() == {"detail": "No existe un libro con id 999999"}


def test_un_libro_prestado_no_se_puede_volver_a_prestar_y_no_dice_a_quien(cliente, encabezado_con_token, alta):
    primera, segunda = alta(nombre="Primera Lectora"), alta(nombre="Segunda Lectora")
    cliente.post("/prestamos", json={"lector_id": primera, "libro_id": 1}, headers=encabezado_con_token)

    respuesta = cliente.post("/prestamos", json={"lector_id": segunda, "libro_id": 1}, headers=encabezado_con_token)
    libro = cliente.get("/libros/1").json()

    assert respuesta.status_code == 409
    assert respuesta.json() == {"detail": "El libro 1 ya está prestado"}
    # GET /libros/{id} (abierta, sin sesión) dice que no está disponible, pero no quién lo tiene.
    assert libro["disponible"] is False
    assert "Primera Lectora" not in str(libro)


def test_un_lector_tiene_2_libros_a_la_vez_y_el_tercero_responde_409(cliente, encabezado_con_token, alta):
    lector_id = alta()

    def prestar(libro_id):
        return cliente.post("/prestamos", json={"lector_id": lector_id, "libro_id": libro_id},
                            headers=encabezado_con_token)

    # No necesita devolver el primero para llevarse el segundo.
    assert prestar(1).status_code == 201
    assert prestar(2).status_code == 201
    tercero = prestar(3)

    assert tercero.status_code == 409
    assert tercero.json() == {"detail": "Tranquilo, voraz lector: devuelve un tesoro al valle y podrás llevarte otro."}
    assert cliente.get("/libros/3").json()["disponible"] is True


def test_al_devolver_un_libro_puede_llevarse_otro(cliente, encabezado_con_token, alta):
    lector_id = alta()
    primero = cliente.post("/prestamos", json={"lector_id": lector_id, "libro_id": 1}, headers=encabezado_con_token)
    cliente.post("/prestamos", json={"lector_id": lector_id, "libro_id": 2}, headers=encabezado_con_token)

    cliente.post(f"/prestamos/{primero.json()['id']}/devolucion", headers=encabezado_con_token)
    tercero = cliente.post("/prestamos", json={"lector_id": lector_id, "libro_id": 3}, headers=encabezado_con_token)

    assert tercero.status_code == 201


def test_devolver_anota_la_fecha_y_libera_el_libro(cliente, encabezado_con_token, alta):
    lector_id = alta()
    prestamo = cliente.post("/prestamos", json={"lector_id": lector_id, "libro_id": 1},
                            headers=encabezado_con_token).json()

    respuesta = cliente.post(f"/prestamos/{prestamo['id']}/devolucion", headers=encabezado_con_token)

    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert cuerpo["fecha_devolucion"] == HOY.isoformat()
    assert cuerpo["vencido"] is False and cuerpo["dias_restantes"] is None and cuerpo["por_vencer"] is False
    assert cliente.get("/libros/1").json()["disponible"] is True


def test_devolver_dos_veces_responde_409_y_un_prestamo_que_no_existe_404(cliente, encabezado_con_token, alta):
    lector_id = alta()
    prestamo_id = cliente.post("/prestamos", json={"lector_id": lector_id, "libro_id": 1},
                               headers=encabezado_con_token).json()["id"]
    cliente.post(f"/prestamos/{prestamo_id}/devolucion", headers=encabezado_con_token)

    otra_vez = cliente.post(f"/prestamos/{prestamo_id}/devolucion", headers=encabezado_con_token)
    no_existe = cliente.post("/prestamos/999999/devolucion", headers=encabezado_con_token)

    assert otra_vez.status_code == 409
    assert otra_vez.json() == {"detail": f"El préstamo {prestamo_id} ya se devolvió"}
    assert no_existe.status_code == 404
    assert no_existe.json() == {"detail": "No existe un préstamo con id 999999"}


def test_prestamos_activos_con_filtros_de_vencidos_y_por_vencer(cliente, encabezado_con_token, alta, sesion_de_prueba):
    uno, otro = alta(nombre="Lector Uno"), alta(nombre="Lector Dos")
    libros = libros_sin_saga(sesion_de_prueba, 5)
    vencido = anotar(sesion_de_prueba, uno, libros[0], dias(-20), dias(-6))
    vence_hoy = anotar(sesion_de_prueba, uno, libros[1], dias(-14), HOY)
    en_3 = anotar(sesion_de_prueba, otro, libros[2], dias(-11), dias(3))
    en_4 = anotar(sesion_de_prueba, otro, libros[3], dias(-10), dias(4))
    anotar(sesion_de_prueba, otro, libros[4], dias(-30), dias(-16), dias(-20))  # devuelto: no sale

    def ids(**filtros):
        respuesta = cliente.get("/prestamos", params=filtros, headers=encabezado_con_token)
        if "limit" not in filtros:
            assert respuesta.headers["X-Total-Prestamos"] == str(len(respuesta.json()))
        return [prestamo["id"] for prestamo in respuesta.json()]

    # Los activos, el que vence primero arriba.
    assert ids() == [vencido.id, vence_hoy.id, en_3.id, en_4.id]
    assert ids(vencidos="true") == [vencido.id]
    assert ids(por_vencer="true") == [vence_hoy.id, en_3.id]
    assert ids(vencidos="true", por_vencer="true") == [vencido.id, vence_hoy.id, en_3.id]
    # skip y limit recortan la página; el total del encabezado no cambia.
    assert ids(limit=1, skip=1) == [vence_hoy.id]
    pagina = cliente.get("/prestamos", params={"limit": 1, "skip": 1}, headers=encabezado_con_token)
    assert pagina.headers["X-Total-Prestamos"] == "4"

    lista = {p["id"]: p for p in cliente.get("/prestamos", headers=encabezado_con_token).json()}
    assert (lista[vencido.id]["vencido"], lista[vencido.id]["dias_restantes"], lista[vencido.id]["por_vencer"]) == (True, -6, False)
    assert (lista[vence_hoy.id]["vencido"], lista[vence_hoy.id]["dias_restantes"], lista[vence_hoy.id]["por_vencer"]) == (False, 0, True)
    assert (lista[en_4.id]["dias_restantes"], lista[en_4.id]["por_vencer"]) == (4, False)
    assert lista[vencido.id]["libro_nombre"] == libros[0].nombre and lista[vencido.id]["lector_nombre"] == "Lector Uno"


# ---------- Detalle, insignias y sagas ----------

def test_el_detalle_trae_lo_que_tiene_su_historial_e_insignias(cliente, encabezado_con_token, alta, sesion_de_prueba):
    lector_id = alta()
    libros = libros_sin_saga(sesion_de_prueba, 3)
    viejo = anotar(sesion_de_prueba, lector_id, libros[0], dias(-40), dias(-26), dias(-30))
    reciente = anotar(sesion_de_prueba, lector_id, libros[1], dias(-20), dias(-6), dias(-8))
    activo = anotar(sesion_de_prueba, lector_id, libros[2], dias(-12), dias(2))

    detalle = cliente.get(f"/lectores/{lector_id}", headers=encabezado_con_token).json()

    assert {campo: detalle[campo] for campo in LECTOR} == LECTOR
    assert [p["id"] for p in detalle["libros_que_tiene"]] == [activo.id]
    assert detalle["libros_que_tiene"][0]["por_vencer"] is True
    # El historial son los devueltos, el más reciente primero.
    assert [p["id"] for p in detalle["historial"]] == [reciente.id, viejo.id]
    assert detalle["prestamos_activos"] == 1
    assert detalle["libros_leidos"] == 2
    assert detalle["lector_frecuente"] is False
    assert detalle["insignias"] == ["Primer paso"]
    assert detalle["siguiente_insignia"] == {"nombre": "Viajero de la Comarca", "faltan": 3}
    assert detalle["sagas"] == []


def test_un_lector_nuevo_no_tiene_insignias(cliente, encabezado_con_token, alta):
    detalle = cliente.get(f"/lectores/{alta()}", headers=encabezado_con_token).json()

    assert detalle["libros_leidos"] == 0 and detalle["insignias"] == [] and detalle["sagas"] == []
    assert detalle["siguiente_insignia"] == {"nombre": "Primer paso", "faltan": 1}
    assert detalle["libros_que_tiene"] == detalle["historial"] == []


def test_el_avance_de_una_saga_y_el_siguiente_que_no_ha_leido_ni_tiene(cliente, encabezado_con_token, alta, sesion_de_prueba):
    lector_id, otra = alta(), alta(nombre="Otra Lectora")
    libros = libros_sin_saga(sesion_de_prueba, 4)
    poner_saga(sesion_de_prueba, "Saga de prueba", libros)  # 1, 2, 3 y 4
    anotar(sesion_de_prueba, lector_id, libros[0], dias(-30), dias(-16), dias(-20))  # leyó el 1
    anotar(sesion_de_prueba, lector_id, libros[2], dias(-15), dias(-1), dias(-3))    # y el 3
    tiene_el_2 = anotar(sesion_de_prueba, lector_id, libros[1], dias(-2), dias(12))   # tiene el 2
    anotar(sesion_de_prueba, otra, libros[3], dias(-2), dias(12))                     # el 4 lo tiene otra lectora

    detalle = cliente.get(f"/lectores/{lector_id}", headers=encabezado_con_token).json()
    activo = detalle["libros_que_tiene"][0]

    assert activo["id"] == tiene_el_2.id
    # Después del 2: el 3 ya lo leyó, así que sigue el 4, que no está disponible.
    assert activo["siguiente_de_la_saga"] == {"id": libros[3].id, "nombre": libros[3].nombre, "disponible": False}
    assert detalle["sagas"] == [{"saga": "Saga de prueba", "leidos": 2, "total": 4}]
    assert detalle["insignias"] == ["Primer paso"]
    # Del 3 (devuelto) también sigue el 4; del 1, el 2 lo tiene y el 3 lo leyó: también el 4.
    assert all(p["siguiente_de_la_saga"]["id"] == libros[3].id for p in detalle["historial"])
    # En la lista de préstamos activos sale lo mismo.
    lista = {p["id"]: p for p in cliente.get("/prestamos", headers=encabezado_con_token).json()}
    assert lista[tiene_el_2.id]["siguiente_de_la_saga"]["id"] == libros[3].id


def test_el_siguiente_de_la_saga_es_null_al_final_o_sin_saga(cliente, encabezado_con_token, alta, sesion_de_prueba):
    lector_id = alta()
    libros = libros_sin_saga(sesion_de_prueba, 3)
    poner_saga(sesion_de_prueba, "Saga de prueba", libros[:2])
    anotar(sesion_de_prueba, lector_id, libros[1], dias(-1), dias(13))  # el último de la saga
    anotar(sesion_de_prueba, lector_id, libros[2], dias(-1), dias(13))  # un libro sin saga

    detalle = cliente.get(f"/lectores/{lector_id}", headers=encabezado_con_token).json()

    assert [p["siguiente_de_la_saga"] for p in detalle["libros_que_tiene"]] == [None, None]
    # Tener un libro de la saga no la empieza: cuenta lo devuelto.
    assert detalle["sagas"] == []


def test_terminar_sagas_da_una_insignia_por_cada_una(cliente, encabezado_con_token, alta, sesion_de_prueba):
    lector_id = alta()
    libros = libros_sin_saga(sesion_de_prueba, 7)
    poner_saga(sesion_de_prueba, "Narnia de prueba", libros[0:2])
    poner_saga(sesion_de_prueba, "Anillos de prueba", libros[2:4])
    poner_saga(sesion_de_prueba, "Terramar de prueba", libros[4:7])
    for libro in libros[0:5]:  # las dos primeras completas y el primero de la tercera
        anotar(sesion_de_prueba, lector_id, libro, dias(-30), dias(-16), dias(-20))

    detalle = cliente.get(f"/lectores/{lector_id}", headers=encabezado_con_token).json()

    assert detalle["libros_leidos"] == 5
    assert detalle["lector_frecuente"] is True
    assert detalle["insignias"] == [
        "Primer paso", "Viajero de la Comarca",
        "Guardián de la saga: Anillos de prueba", "Guardián de la saga: Narnia de prueba",
    ]
    assert detalle["siguiente_insignia"] == {"nombre": "Montaraz", "faltan": 5}
    assert detalle["sagas"] == [
        {"saga": "Anillos de prueba", "leidos": 2, "total": 2},
        {"saga": "Narnia de prueba", "leidos": 2, "total": 2},
        {"saga": "Terramar de prueba", "leidos": 1, "total": 3},
    ]


# ---------- Disponibilidad en el catálogo y privacidad ----------

def test_los_libros_dicen_si_estan_disponibles_sin_datos_del_lector(cliente, encabezado_con_token, alta):
    lector_id = alta(nombre="Lectora Reservada")
    cliente.post("/prestamos", json={"lector_id": lector_id, "libro_id": 2}, headers=encabezado_con_token)

    libros = {libro["id"]: libro for libro in cliente.get("/libros", params={"limit": 3}).json()}

    assert libros[1]["disponible"] is True and libros[2]["disponible"] is False
    assert all(set(libro) == {
        "id", "nombre", "autor_id", "editorial_id", "isbn", "categoria", "nivel_lectura",
        "saga", "numero_en_saga", "disponible",
    } for libro in libros.values())
    assert "Lectora Reservada" not in str(libros)


def test_el_recomendador_no_recibe_datos_de_los_lectores(cliente, encabezado_con_token, alta, recomendador_falso):
    lector_id = alta(nombre="Lectora Reservada", direccion="Calle Escondida 7")
    cliente.post("/prestamos", json={"lector_id": lector_id, "libro_id": 1}, headers=encabezado_con_token)
    recibido = []
    recomendador_falso(lambda gusto, catalogo: recibido.append(catalogo) or [])

    cliente.post("/recomendaciones", json={"gusto": "novelas mexicanas"}, headers=encabezado_con_token)

    assert set(recibido[0][0]) == {"id", "nombre", "autor", "editorial"}
    assert "Lectora Reservada" not in str(recibido) and "Calle Escondida" not in str(recibido)


# ---------- Peticiones simultáneas (conexiones de verdad) ----------

@pytest.fixture
def mostrador_real(credenciales_de_ximena):
    """Un cliente con sesiones de verdad: cada petición, su propia conexión y su propio commit.

    Da de alta lectores con `lector()`, presta libros sembrados que nadie tiene, y al final borra todo lo que creó.
    """
    app.dependency_overrides.clear()
    cliente = TestClient(app)
    token = cliente.post("/login", data=credenciales_de_ximena).json()["access_token"]
    encabezado = {"Authorization": f"Bearer {token}"}
    creados = []

    class Real:
        def __init__(self):
            self.cliente, self.encabezado = cliente, encabezado
            with Sesion() as sesion:
                # Los últimos libros del catálogo, que ninguna otra prueba usa.
                self.libros = list(sesion.scalars(select(Libro.id).order_by(Libro.id.desc()).limit(3)))

        def lector(self, nombre="Lector Simultáneo"):
            respuesta = cliente.post("/lectores", json={**LECTOR, "nombre": nombre}, headers=encabezado)
            creados.append(respuesta.json()["id"])
            return creados[-1]

        def prestar(self, lector_id, libro_id):
            return TestClient(app).post("/prestamos", json={"lector_id": lector_id, "libro_id": libro_id},
                                        headers=encabezado)

        def devolver(self, prestamo_id):
            return TestClient(app).post(f"/prestamos/{prestamo_id}/devolucion", headers=encabezado)

    yield Real()
    with Sesion() as sesion:
        sesion.execute(delete(Prestamo).where(Prestamo.usuario_id.in_(creados)))
        sesion.execute(delete(Usuario).where(Usuario.id.in_(creados)))
        sesion.commit()


def a_la_vez(*peticiones):
    """Corre las peticiones en hilos que arrancan juntos y devuelve sus respuestas en el mismo orden."""
    barrera = threading.Barrier(len(peticiones))
    respuestas = [None] * len(peticiones)

    def correr(indice, peticion):
        barrera.wait()
        respuestas[indice] = peticion()

    hilos = [threading.Thread(target=correr, args=(i, p)) for i, p in enumerate(peticiones)]
    for hilo in hilos:
        hilo.start()
    for hilo in hilos:
        hilo.join(timeout=30)
    return respuestas


def test_un_prestamo_espera_el_candado_del_lector_y_no_se_pasa_del_maximo(mostrador_real):
    lector_id = mostrador_real.lector()
    a, b, c = mostrador_real.libros
    resultado = {}
    # Otra petición va a la mitad: ya tiene el candado del lector y anotó sus dos libros, pero no ha confirmado.
    with Sesion() as otra:
        otra.scalar(select(Usuario.id).where(Usuario.id == lector_id).with_for_update())
        otra.add_all([Prestamo(usuario_id=lector_id, libro_id=libro, fecha_inicio=HOY, fecha_entrega=dias(14))
                      for libro in (a, b)])
        otra.flush()
        hilo = threading.Thread(target=lambda: resultado.update(respuesta=mostrador_real.prestar(lector_id, c)))
        hilo.start()
        hilo.join(timeout=1)
        assert hilo.is_alive(), "el préstamo no esperó el candado del lector"
        otra.commit()
    hilo.join(timeout=30)

    assert resultado["respuesta"].status_code == 409
    assert resultado["respuesta"].json() == {"detail": MENSAJE_MAXIMO}


def test_un_prestamo_espera_el_candado_del_libro(mostrador_real):
    primera, segunda = mostrador_real.lector("Primera"), mostrador_real.lector("Segunda")
    libro = mostrador_real.libros[0]
    resultado = {}
    with Sesion() as otra:
        otra.scalar(select(Usuario.id).where(Usuario.id == primera).with_for_update())
        otra.scalar(select(Libro.id).where(Libro.id == libro).with_for_update())
        otra.add(Prestamo(usuario_id=primera, libro_id=libro, fecha_inicio=HOY, fecha_entrega=dias(14)))
        otra.flush()
        hilo = threading.Thread(target=lambda: resultado.update(respuesta=mostrador_real.prestar(segunda, libro)))
        hilo.start()
        hilo.join(timeout=1)
        assert hilo.is_alive(), "el préstamo no esperó el candado del libro"
        otra.commit()
    hilo.join(timeout=30)

    assert resultado["respuesta"].status_code == 409
    assert resultado["respuesta"].json() == {"detail": f"El libro {libro} ya está prestado"}


def test_dos_prestamos_simultaneos_del_mismo_libro_solo_registran_uno(mostrador_real):
    libro = mostrador_real.libros[0]
    lectores = [mostrador_real.lector(f"Lector {n}") for n in range(4)]

    respuestas = a_la_vez(*(lambda lector_id=lector_id: mostrador_real.prestar(lector_id, libro) for lector_id in lectores))

    assert sorted(r.status_code for r in respuestas) == [201, 409, 409, 409]
    with Sesion() as sesion:
        assert sesion.query(Prestamo).filter_by(libro_id=libro, fecha_devolucion=None).count() == 1


def test_prestamos_simultaneos_a_un_lector_no_pasan_del_maximo(mostrador_real):
    lector_id = mostrador_real.lector()

    respuestas = a_la_vez(*(lambda libro=libro: mostrador_real.prestar(lector_id, libro) for libro in mostrador_real.libros))

    assert sorted(r.status_code for r in respuestas) == [201, 201, 409]
    assert [r.json() for r in respuestas if r.status_code == 409] == [{"detail": MENSAJE_MAXIMO}]


def test_dos_devoluciones_simultaneas_solo_cuentan_una(mostrador_real):
    lector_id = mostrador_real.lector()
    prestamo_id = mostrador_real.prestar(lector_id, mostrador_real.libros[0]).json()["id"]

    respuestas = a_la_vez(lambda: mostrador_real.devolver(prestamo_id), lambda: mostrador_real.devolver(prestamo_id))

    assert sorted(r.status_code for r in respuestas) == [200, 409]


# ---------- La migración ----------

def test_la_migracion_sube_baja_y_vuelve_a_subir():
    """En una base temporal: upgrade → downgrade → upgrade, y que los modelos coincidan con la migración."""
    url = make_url(obtener_configuracion().url_base_de_pruebas.get_secret_value())
    url_temporal = url.set(database=f"{url.database}_migraciones").render_as_string(hide_password=False)
    entorno = {**os.environ, "URL_BASE_DE_DATOS": url_temporal, "PYTHONIOENCODING": "utf-8"}

    def alembic(*argumentos):
        corrida = subprocess.run([sys.executable, "-m", "alembic", *argumentos], cwd=RAIZ_BACKEND, env=entorno,
                                 capture_output=True, text=True, encoding="utf-8")
        # Si falla, se muestra lo que dijo Alembic, sin la contraseña de la base.
        salida = (corrida.stdout + corrida.stderr).replace(url.password or "\0", "***")
        assert corrida.returncode == 0, salida
        return salida

    def columnas_y_reglas():
        temporal = create_engine(url_temporal)
        try:
            revisor = inspect(temporal)
            return (
                {tabla: {c["name"] for c in revisor.get_columns(tabla)} for tabla in ("usuarios", "prestamos", "libros")},
                {i["name"] for i in revisor.get_indexes("prestamos")},
                {r["name"] for tabla in ("usuarios", "prestamos", "libros") for r in revisor.get_check_constraints(tabla)},
            )
        finally:
            temporal.dispose()

    borrar_base(url_temporal)
    crear_base_si_no_existe(url_temporal)
    try:
        alembic("upgrade", "head")
        columnas, indices, reglas = columnas_y_reglas()
        assert "grado" in columnas["usuarios"] and "fecha_devolucion" in columnas["prestamos"]
        assert {"saga", "numero_en_saga"} <= columnas["libros"]
        assert {"uq_prestamos_libro_sin_devolver", "ix_prestamos_usuario_id"} <= indices
        assert {"ck_usuarios_grado", "ck_prestamos_entrega_despues_del_inicio",
                "ck_prestamos_devolucion_despues_del_inicio", "ck_libros_saga_completa"} <= reglas
        # Los modelos y la migración dicen lo mismo: autogenerate no encuentra nada pendiente.
        assert "No new upgrade operations detected" in alembic("check")

        alembic("downgrade", "eaa9e6a143b3")
        columnas, indices, reglas = columnas_y_reglas()
        assert "grado" not in columnas["usuarios"] and "fecha_devolucion" not in columnas["prestamos"]
        assert not {"saga", "numero_en_saga"} & columnas["libros"]
        assert indices == set() and reglas == set()

        alembic("upgrade", "head")
        assert "grado" in columnas_y_reglas()[0]["usuarios"]
    finally:
        borrar_base(url_temporal)


def test_la_base_no_deja_dos_prestamos_sin_devolver_del_mismo_libro(sesion_de_prueba, alta):
    """La última red, aunque alguien se saltara las rutas."""
    from sqlalchemy.exc import IntegrityError

    lector_id = alta()
    libro = libros_sin_saga(sesion_de_prueba, 1)[0]
    anotar(sesion_de_prueba, lector_id, libro, HOY, dias(14))
    punto = sesion_de_prueba.begin_nested()

    with pytest.raises(IntegrityError, match="uq_prestamos_libro_sin_devolver"):
        anotar(sesion_de_prueba, lector_id, libro, HOY, dias(14))
    punto.rollback()


# ---------- Los 422 que documenta docs/contrato-api.md ----------

@pytest.mark.parametrize("metodo, ruta, cuerpo, esperado", [
    ("post", "/lectores", {**LECTOR, "grado": "Kínder"},
     {"type": "literal_error", "loc": ["body", "grado"],
      "msg": "Input should be 'Secundaria', 'Preparatoria' or 'Universidad'"}),
    ("post", "/lectores", {**LECTOR, "direccion": "  "},
     {"type": "value_error", "loc": ["body", "direccion"], "msg": "Value error, La dirección no puede ser solo espacios"}),
    ("post", "/prestamos", {"lector_id": 1, "libro_id": 1, "fecha_entrega": "2030-01-01"},
     {"type": "extra_forbidden", "loc": ["body", "fecha_entrega"], "msg": "Extra inputs are not permitted"}),
    ("get", "/prestamos?vencidos=quizas", None,
     {"type": "bool_parsing", "loc": ["query", "vencidos"],
      "msg": "Input should be a valid boolean, unable to interpret input"}),
    ("get", "/lectores?nombre=" + "x" * 101, None,
     {"type": "string_too_long", "loc": ["query", "nombre"], "msg": "String should have at most 100 characters"}),
    # Antes, los tres de abajo eran 500: PostgreSQL no acepta el carácter nulo ni un OFFSET que no cabe en BIGINT.
    ("get", "/lectores?nombre=a%00b", None,
     {"type": "value_error", "loc": ["query", "nombre"], "msg": "Value error, La búsqueda no puede tener caracteres nulos"}),
    ("get", "/lectores?skip=99999999999999999999", None,
     {"type": "less_than_equal", "loc": ["query", "skip"], "msg": "Input should be less than or equal to 1000000"}),
    ("get", "/prestamos?skip=99999999999999999999", None,
     {"type": "less_than_equal", "loc": ["query", "skip"], "msg": "Input should be less than or equal to 1000000"}),
    ("post", "/lectores", {**LECTOR, "nombre": "Ángela\x00Núñez"},
     {"type": "value_error", "loc": ["body", "nombre"], "msg": "Value error, El nombre no puede tener caracteres nulos"}),
    ("post", "/lectores", {**LECTOR, "direccion": "Calle del Río\x00 4"},
     {"type": "value_error", "loc": ["body", "direccion"], "msg": "Value error, La dirección no puede tener caracteres nulos"}),
    ("put", "/lectores/1", {**LECTOR, "nombre": "\x00"},
     {"type": "value_error", "loc": ["body", "nombre"], "msg": "Value error, El nombre no puede tener caracteres nulos"}),
], ids=["grado", "direccion-espacios", "fecha-entrega", "vencidos", "nombre-largo", "busqueda-nulo", "skip-lectores",
        "skip-prestamos", "nombre-nulo", "direccion-nulo", "editar-nombre-nulo"])
def test_los_422_del_contrato(cliente, encabezado_con_token, metodo, ruta, cuerpo, esperado):
    respuesta = cliente.request(metodo, ruta, json=cuerpo, headers=encabezado_con_token)

    assert respuesta.status_code == 422
    error = respuesta.json()["detail"][0]
    assert {campo: error[campo] for campo in esperado} == esperado


def test_el_skip_maximo_si_se_acepta_en_lectores_y_prestamos(cliente, encabezado_con_token):
    for ruta in ("/lectores", "/prestamos"):
        respuesta = cliente.get(ruta, params={"skip": MAXIMO_SKIP}, headers=encabezado_con_token)

        assert respuesta.status_code == 200 and respuesta.json() == []
