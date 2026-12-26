"""Las reglas del mostrador: lectores, préstamos, devoluciones, insignias y sagas.

Todo lo calcula este código: si un préstamo está vencido, cuántos días le quedan, las insignias y el siguiente libro
de la saga. Nada pasa por la IA, y ningún dato de los lectores sale hacia Gemini.

Peticiones simultáneas: un préstamo o una devolución bloquea primero la fila del lector y luego la del libro
(SELECT ... FOR UPDATE), siempre en ese orden, para que dos peticiones nunca se esperen en círculo. Las cuentas se
hacen después de tener los dos candados y con una consulta nueva, así que ven lo que la otra petición ya guardó. Además,
el índice único parcial uq_prestamos_libro_sin_devolver hace que la base rechace un segundo préstamo sin devolver del
mismo libro aunque algo se colara.
"""
from collections import defaultdict
from datetime import date, timedelta

from sqlalchemy import distinct, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.catalogo import contiene_sin_acentos
from app.excepciones import ConflictoDePrestamoError, NoEncontradoError
from app.modelos import Libro, Prestamo, Usuario

# Cuántos libros puede tener un lector sin devolver a la vez.
MAXIMO_LIBROS_SIN_DEVOLVER = 2
DIAS_DE_PRESTAMO = 14
# Un préstamo está "por vencer" cuando le faltan de 0 a DIAS_PARA_AVISAR días.
DIAS_PARA_AVISAR = 3
# Un lector es frecuente cuando ya devolvió esta cantidad de libros distintos.
LIBROS_PARA_SER_FRECUENTE = 5
# (libros distintos ya devueltos, nombre de la insignia), de menor a mayor.
INSIGNIAS_POR_LIBROS = (
    (1, "Primer paso"),
    (5, "Viajero de la Comarca"),
    (10, "Montaraz"),
    (20, "Poseedor del conocimiento"),
)
PREFIJO_INSIGNIA_DE_SAGA = "Guardián de la saga: "

MENSAJE_MAXIMO = "Tranquilo, voraz lector: devuelve un tesoro al valle y podrás llevarte otro."


# ---------- Cálculos (sin base de datos) ----------

def estado_del_plazo(fecha_entrega: date, fecha_devolucion: date | None, hoy: date) -> dict:
    """vencido, dias_restantes y por_vencer. Solo cuentan mientras el libro no se ha devuelto."""
    if fecha_devolucion is not None:
        return {"vencido": False, "dias_restantes": None, "por_vencer": False}
    dias = (fecha_entrega - hoy).days
    return {"vencido": dias < 0, "dias_restantes": dias, "por_vencer": 0 <= dias <= DIAS_PARA_AVISAR}


def insignias_por_libros(libros_leidos: int) -> list[str]:
    return [nombre for minimo, nombre in INSIGNIAS_POR_LIBROS if libros_leidos >= minimo]


def siguiente_insignia(libros_leidos: int) -> dict | None:
    """La próxima insignia por libros leídos y cuántos libros le faltan, o None si ya las tiene todas."""
    for minimo, nombre in INSIGNIAS_POR_LIBROS:
        if libros_leidos < minimo:
            return {"nombre": nombre, "faltan": minimo - libros_leidos}
    return None


def es_lector_frecuente(libros_leidos: int) -> bool:
    return libros_leidos >= LIBROS_PARA_SER_FRECUENTE


def siguiente_de_la_saga(libro: Libro, libros_de_la_saga: list[Libro], leidos: set[int], tiene: set[int]):
    """El primer libro de la misma saga, después de `libro`, que el lector no ha leído ni tiene; o None.

    `libros_de_la_saga` va ordenada por numero_en_saga.
    """
    if libro.saga is None:
        return None
    for otro in libros_de_la_saga:
        if otro.numero_en_saga > libro.numero_en_saga and otro.id not in leidos and otro.id not in tiene:
            return otro
    return None


# ---------- El mostrador ----------

class Mostrador:
    """La lógica de lectores y préstamos sobre una sesión. Lanza NoEncontradoError (404) y ConflictoDePrestamoError (409)."""

    def __init__(self, sesion: Session):
        self._sesion = sesion

    # ----- Lectores -----

    def buscar_lector(self, lector_id: int) -> Usuario:
        lector = self._sesion.get(Usuario, lector_id)
        if lector is None:
            raise NoEncontradoError(f"No existe un lector con id {lector_id}")
        return lector

    def buscar_lectores(self, nombre: str | None, skip: int, limit: int) -> tuple[int, list[dict]]:
        """(total con el filtro, la página). Cada lector trae prestamos_activos y lector_frecuente en la misma consulta."""
        activos = (
            select(func.count(Prestamo.id))
            .where(Prestamo.usuario_id == Usuario.id, Prestamo.fecha_devolucion.is_(None))
            .correlate(Usuario).scalar_subquery()
        )
        leidos = (
            select(func.count(distinct(Prestamo.libro_id)))
            .where(Prestamo.usuario_id == Usuario.id, Prestamo.fecha_devolucion.is_not(None))
            .correlate(Usuario).scalar_subquery()
        )
        filtros = []
        if nombre is not None and nombre.strip():
            filtros.append(contiene_sin_acentos(Usuario.nombre, nombre.strip()))

        total = self._sesion.scalar(select(func.count(Usuario.id)).where(*filtros))
        filas = self._sesion.execute(
            select(Usuario, activos, leidos).where(*filtros)
            .order_by(Usuario.nombre, Usuario.id).offset(skip).limit(limit)
        ).all()
        pagina = [
            {**_datos_del_lector(lector), "prestamos_activos": n_activos, "lector_frecuente": es_lector_frecuente(n_leidos)}
            for lector, n_activos, n_leidos in filas
        ]
        return total, pagina

    def dar_de_alta(self, datos: dict) -> Usuario:
        lector = Usuario(**datos)
        self._sesion.add(lector)
        self._sesion.commit()
        return lector

    def editar(self, lector_id: int, datos: dict) -> Usuario:
        lector = self.buscar_lector(lector_id)
        for campo, valor in datos.items():
            setattr(lector, campo, valor)
        self._sesion.commit()
        return lector

    def detalle(self, lector_id: int) -> dict:
        """El lector con los libros que tiene, su historial, sus insignias y su avance en cada saga."""
        lector = self.buscar_lector(lector_id)
        prestamos = self._sesion.scalars(
            select(Prestamo).options(joinedload(Prestamo.libro), joinedload(Prestamo.usuario))
            .where(Prestamo.usuario_id == lector_id).order_by(Prestamo.id)
        ).all()
        leidos = {p.libro_id for p in prestamos if p.fecha_devolucion is not None}
        tiene = {p.libro_id for p in prestamos if p.fecha_devolucion is None}
        por_saga = self._libros_de_sagas({p.libro.saga for p in prestamos if p.libro.saga})
        armados = self._armar(prestamos, {lector_id: (leidos, tiene)}, por_saga)

        # Una saga está empezada si ya devolvió uno de sus libros, y terminada si devolvió todos los del catálogo.
        sagas = []
        for saga in sorted({p.libro.saga for p in prestamos if p.libro.saga and p.libro_id in leidos}):
            libros = por_saga[saga]
            sagas.append({"saga": saga, "leidos": sum(libro.id in leidos for libro in libros), "total": len(libros)})
        terminadas = [avance["saga"] for avance in sagas if avance["leidos"] == avance["total"]]

        return {
            **_datos_del_lector(lector),
            "prestamos_activos": len(tiene),
            "lector_frecuente": es_lector_frecuente(len(leidos)),
            "libros_leidos": len(leidos),
            "insignias": insignias_por_libros(len(leidos)) + [PREFIJO_INSIGNIA_DE_SAGA + saga for saga in terminadas],
            "siguiente_insignia": siguiente_insignia(len(leidos)),
            "sagas": sagas,
            "libros_que_tiene": sorted(
                (a for a in armados if a["fecha_devolucion"] is None), key=lambda a: (a["fecha_entrega"], a["id"])
            ),
            "historial": sorted(
                (a for a in armados if a["fecha_devolucion"] is not None),
                key=lambda a: (a["fecha_devolucion"], a["id"]), reverse=True,
            ),
        }

    # ----- Préstamos -----

    def prestar(self, lector_id: int, libro_id: int) -> dict:
        """Registra un préstamo de DIAS_DE_PRESTAMO días."""
        sesion = self._sesion
        # Los candados: primero el lector y luego el libro, siempre en este orden.
        if sesion.scalar(select(Usuario.id).where(Usuario.id == lector_id).with_for_update()) is None:
            raise NoEncontradoError(f"No existe un lector con id {lector_id}")
        if sesion.scalar(select(Libro.id).where(Libro.id == libro_id).with_for_update()) is None:
            raise NoEncontradoError(f"No existe un libro con id {libro_id}")

        # Con los dos candados puestos, estas consultas ya ven lo que otra petición haya guardado antes.
        if sesion.scalar(select(func.count(Prestamo.id)).where(
            Prestamo.libro_id == libro_id, Prestamo.fecha_devolucion.is_(None)
        )):
            raise ConflictoDePrestamoError(f"El libro {libro_id} ya está prestado")
        sin_devolver = sesion.scalar(select(func.count(Prestamo.id)).where(
            Prestamo.usuario_id == lector_id, Prestamo.fecha_devolucion.is_(None)
        ))
        if sin_devolver >= MAXIMO_LIBROS_SIN_DEVOLVER:
            raise ConflictoDePrestamoError(MENSAJE_MAXIMO)

        hoy = date.today()
        prestamo = Prestamo(
            usuario_id=lector_id, libro_id=libro_id,
            fecha_inicio=hoy, fecha_entrega=hoy + timedelta(days=DIAS_DE_PRESTAMO),
        )
        sesion.add(prestamo)
        try:
            sesion.commit()
        except IntegrityError:
            # La última red: el índice único parcial no deja dos préstamos sin devolver del mismo libro.
            sesion.rollback()
            raise ConflictoDePrestamoError(f"El libro {libro_id} ya está prestado")
        return self._uno(prestamo.id)

    def devolver(self, prestamo_id: int) -> dict:
        """Registra la devolución con la fecha de hoy."""
        sesion = self._sesion
        datos = sesion.execute(
            select(Prestamo.usuario_id, Prestamo.libro_id).where(Prestamo.id == prestamo_id)
        ).first()
        if datos is None:
            raise NoEncontradoError(f"No existe un préstamo con id {prestamo_id}")
        # El mismo orden de candados que al prestar: lector y luego libro.
        sesion.scalar(select(Usuario.id).where(Usuario.id == datos.usuario_id).with_for_update())
        sesion.scalar(select(Libro.id).where(Libro.id == datos.libro_id).with_for_update())
        # Solo cambia si sigue sin devolver: de dos devoluciones a la vez, la segunda no encuentra nada que cambiar.
        devuelto = sesion.execute(
            update(Prestamo)
            .where(Prestamo.id == prestamo_id, Prestamo.fecha_devolucion.is_(None))
            .values(fecha_devolucion=date.today())
            .returning(Prestamo.id)
        ).first()
        if devuelto is None:
            raise ConflictoDePrestamoError(f"El préstamo {prestamo_id} ya se devolvió")
        sesion.commit()
        return self._uno(prestamo_id)

    def prestamos_activos(self, vencidos: bool, por_vencer: bool, skip: int, limit: int) -> tuple[int, list[dict]]:
        """(total con el filtro, la página) de los préstamos sin devolver, el que vence primero arriba.

        vencidos=True deja los vencidos y por_vencer=True los que vencen en DIAS_PARA_AVISAR días o menos; con los dos,
        salen ambos grupos.
        """
        hoy = date.today()
        filtros = [Prestamo.fecha_devolucion.is_(None)]
        grupos = []
        if vencidos:
            grupos.append(Prestamo.fecha_entrega < hoy)
        if por_vencer:
            grupos.append(Prestamo.fecha_entrega.between(hoy, hoy + timedelta(days=DIAS_PARA_AVISAR)))
        if grupos:
            filtros.append(or_(*grupos))

        total = self._sesion.scalar(select(func.count(Prestamo.id)).where(*filtros))
        prestamos = self._sesion.scalars(
            select(Prestamo).options(joinedload(Prestamo.libro), joinedload(Prestamo.usuario))
            .where(*filtros).order_by(Prestamo.fecha_entrega, Prestamo.id).offset(skip).limit(limit)
        ).all()
        return total, self._armar(prestamos)

    # ----- Armado de las respuestas (un número fijo de consultas, no una por fila) -----

    def _uno(self, prestamo_id: int) -> dict:
        prestamo = self._sesion.scalars(
            select(Prestamo).options(joinedload(Prestamo.libro), joinedload(Prestamo.usuario))
            .where(Prestamo.id == prestamo_id)
        ).one()
        return self._armar([prestamo])[0]

    def _libros_de_sagas(self, sagas: set[str]) -> dict[str, list[Libro]]:
        """{saga: sus libros del catálogo, por numero_en_saga}, en una sola consulta."""
        por_saga = defaultdict(list)
        if sagas:
            for libro in self._sesion.scalars(
                select(Libro).where(Libro.saga.in_(sagas)).order_by(Libro.saga, Libro.numero_en_saga)
            ):
                por_saga[libro.saga].append(libro)
        return por_saga

    def _lecturas(self, lector_ids: set[int]) -> dict[int, tuple[set[int], set[int]]]:
        """{lector_id: (libros que ya devolvió, libros que tiene)}, en una sola consulta."""
        lecturas = {lector_id: (set(), set()) for lector_id in lector_ids}
        if lector_ids:
            for usuario_id, libro_id, fecha_devolucion in self._sesion.execute(
                select(Prestamo.usuario_id, Prestamo.libro_id, Prestamo.fecha_devolucion)
                .where(Prestamo.usuario_id.in_(lector_ids))
            ):
                leidos, tiene = lecturas[usuario_id]
                (tiene if fecha_devolucion is None else leidos).add(libro_id)
        return lecturas

    def _armar(self, prestamos, lecturas=None, por_saga=None) -> list[dict]:
        """Convierte préstamos (con libro y usuario ya cargados) en el formato de PrestamoLeer."""
        hoy = date.today()
        if lecturas is None:
            lecturas = self._lecturas({p.usuario_id for p in prestamos})
        if por_saga is None:
            por_saga = self._libros_de_sagas({p.libro.saga for p in prestamos if p.libro.saga})
        armados = []
        for prestamo in prestamos:
            leidos, tiene = lecturas[prestamo.usuario_id]
            siguiente = siguiente_de_la_saga(prestamo.libro, por_saga.get(prestamo.libro.saga, []), leidos, tiene)
            armados.append({
                "id": prestamo.id,
                "libro_id": prestamo.libro_id,
                "libro_nombre": prestamo.libro.nombre,
                "lector_id": prestamo.usuario_id,
                "lector_nombre": prestamo.usuario.nombre,
                "fecha_inicio": prestamo.fecha_inicio,
                "fecha_entrega": prestamo.fecha_entrega,
                "fecha_devolucion": prestamo.fecha_devolucion,
                **estado_del_plazo(prestamo.fecha_entrega, prestamo.fecha_devolucion, hoy),
                "siguiente_de_la_saga": (
                    {"id": siguiente.id, "nombre": siguiente.nombre, "disponible": siguiente.disponible}
                    if siguiente else None
                ),
            })
        return armados


def _datos_del_lector(lector: Usuario) -> dict:
    return {
        "id": lector.id, "nombre": lector.nombre, "edad": lector.edad,
        "direccion": lector.direccion, "grado": lector.grado,
    }
