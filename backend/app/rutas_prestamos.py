"""Las rutas de lectores y préstamos. Todas piden el gafete (sesión de bibliotecaria).

La lógica vive en app/prestamos.py; aquí solo se reciben los datos y se traducen los errores a HTTP.
"""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from app.basedatos import obtener_sesion
from app.esquemas import (
    BUSQUEDA_SIN_NULOS, MAXIMO_SKIP, LectorActualizar, LectorCrear, LectorDetalle, LectorEnLista, LectorLeer,
    PrestamoLeer, PrestamoPedir,
)
from app.excepciones import ConflictoDePrestamoError, NoEncontradoError
from app.prestamos import Mostrador
from app.seguridad import bibliotecario_actual

router = APIRouter(dependencies=[Depends(bibliotecario_actual)], tags=["Lectores y préstamos"])

# Igual que X-Total-Libros: el total con el filtro, sin contar skip ni limit.
ENCABEZADO_TOTAL_LECTORES = "X-Total-Lectores"
ENCABEZADO_TOTAL_PRESTAMOS = "X-Total-Prestamos"


def _atender(funcion, *argumentos):
    """Corre una operación del mostrador y convierte sus errores en 404 o 409."""
    try:
        return funcion(*argumentos)
    except NoEncontradoError as error:
        raise HTTPException(status_code=404, detail=str(error))
    except ConflictoDePrestamoError as error:
        raise HTTPException(status_code=409, detail=str(error))


# ---------- Lectores ----------

@router.get("/lectores", response_model=list[LectorEnLista])
def buscar_lectores(
    respuesta: Response,
    nombre: Annotated[str | None, Query(max_length=100), BUSQUEDA_SIN_NULOS] = None,
    skip: int = Query(default=0, ge=0, le=MAXIMO_SKIP),
    limit: int = Query(default=10, ge=1, le=100),
    sesion: Session = Depends(obtener_sesion),
):
    total, pagina = Mostrador(sesion).buscar_lectores(nombre, skip, limit)
    respuesta.headers[ENCABEZADO_TOTAL_LECTORES] = str(total)
    return pagina


@router.post("/lectores", response_model=LectorLeer, status_code=201)
def dar_de_alta_lector(datos: LectorCrear, sesion: Session = Depends(obtener_sesion)):
    return Mostrador(sesion).dar_de_alta(datos.model_dump())


@router.get("/lectores/{lector_id}", response_model=LectorDetalle)
def ver_lector(lector_id: int, sesion: Session = Depends(obtener_sesion)):
    return _atender(Mostrador(sesion).detalle, lector_id)


@router.put("/lectores/{lector_id}", response_model=LectorLeer)
def editar_lector(lector_id: int, datos: LectorActualizar, sesion: Session = Depends(obtener_sesion)):
    return _atender(Mostrador(sesion).editar, lector_id, datos.model_dump())


# ---------- Préstamos ----------

@router.post("/prestamos", response_model=PrestamoLeer, status_code=201)
def registrar_prestamo(datos: PrestamoPedir, sesion: Session = Depends(obtener_sesion)):
    return _atender(Mostrador(sesion).prestar, datos.lector_id, datos.libro_id)


@router.post("/prestamos/{prestamo_id}/devolucion", response_model=PrestamoLeer)
def registrar_devolucion(prestamo_id: int, sesion: Session = Depends(obtener_sesion)):
    return _atender(Mostrador(sesion).devolver, prestamo_id)


@router.get("/prestamos", response_model=list[PrestamoLeer])
def listar_prestamos_activos(
    respuesta: Response,
    vencidos: bool = False,
    por_vencer: bool = False,
    skip: int = Query(default=0, ge=0, le=MAXIMO_SKIP),
    limit: int = Query(default=10, ge=1, le=100),
    sesion: Session = Depends(obtener_sesion),
):
    total, pagina = Mostrador(sesion).prestamos_activos(vencidos, por_vencer, skip, limit)
    respuesta.headers[ENCABEZADO_TOTAL_PRESTAMOS] = str(total)
    return pagina
