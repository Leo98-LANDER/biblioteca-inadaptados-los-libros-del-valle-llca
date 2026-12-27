from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, Response
from fastapi.responses import FileResponse
from fastapi.security import OAuth2PasswordRequestForm
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session, joinedload

from app import chat, ia, portadas, rutas_prestamos
from app.basedatos import obtener_sesion
from app.catalogo import Catalogo, filtro_por_titulo
from app.esquemas import (
    BUSQUEDA_SIN_NULOS, MAXIMO_SKIP, AutorLeer, EditorialLeer, LibroCrear, LibroGuardado, LibroLeer, LibrosActualizar,
    RecomendacionLeer, RecomendacionPedir, Token,
)
from app.excepciones import ErrorAlDescargarPortada, ErrorDelProveedorIA, LibroNoEncontradoError
from app.modelos import Autor, Bibliotecario, Editorial, Libro
from app.seguridad import (
    HASH_PARA_CORREOS_QUE_NO_EXISTEN, bibliotecario_actual, crear_token, verificar_contrasena,
)


app = FastAPI(title="Biblioteca Inadaptados", version="0.1.1")

# El gafete: las rutas que escriben exigen un token válido de un bibliotecario.
gafete = [Depends(bibliotecario_actual)]

# GET /libros dice en este encabezado cuántos libros hay en total (con el filtro, sin el recorte).
ENCABEZADO_TOTAL = "X-Total-Libros"


def buscar_libro(libro_id: int, sesion: Session) -> Libro:
    try:
        return Catalogo(sesion).buscar(libro_id)
    except LibroNoEncontradoError as error:
        raise HTTPException(status_code=404, detail=str(error))


def revisar_referencias(datos: LibroCrear, sesion: Session) -> None:
    if sesion.get(Autor, datos.autor_id) is None:
        raise HTTPException(status_code=400, detail=f"No existe un autor con ese id: {datos.autor_id}")
    if sesion.get(Editorial, datos.editorial_id) is None:
        raise HTTPException(status_code=400, detail=f"No existe una editorial con ese id {datos.editorial_id}")


# "/" queda libre para el front; la comprobación de que la API responde vive aquí.
@app.get("/salud")
def salud():
    return {"mensaje": "Biblioteca Inadaptados, en línea"}


# Ordenados por id, como los demás listados de la API. El front los ordena por nombre para sus listas.
@app.get("/autores", response_model=list[AutorLeer])
def listar_autores(sesion: Session = Depends(obtener_sesion)):
    return sesion.query(Autor).order_by(Autor.id).all()


@app.get("/editoriales", response_model=list[EditorialLeer])
def listar_editoriales(sesion: Session = Depends(obtener_sesion)):
    return sesion.query(Editorial).order_by(Editorial.id).all()


@app.post("/login", response_model=Token)
def login(
    formulario: OAuth2PasswordRequestForm = Depends(),
    sesion: Session = Depends(obtener_sesion),
):
    # Un correo con el carácter nulo no puede existir (PostgreSQL ni lo compara): se trata como uno que no existe.
    if "\x00" in formulario.username:
        bibliotecario = None
    else:
        bibliotecario = sesion.query(Bibliotecario).filter_by(correo=formulario.username).first()
    if bibliotecario is None:
        # Se verifica igual, contra un hash fijo, para que un correo sin cuenta tarde lo mismo en responder.
        verificar_contrasena(formulario.password, HASH_PARA_CORREOS_QUE_NO_EXISTEN)
        raise HTTPException(status_code=401, detail="Correo o contraseña incorrectos")
    if not verificar_contrasena(formulario.password, bibliotecario.contrasena_hash):
        raise HTTPException(status_code=401, detail="Correo o contraseña incorrectos")

    return Token(access_token=crear_token(bibliotecario.correo))


@app.get("/libros", response_model=list[LibroLeer])
def listar_libros(
    respuesta: Response,
    autor_id: int | None = None,
    titulo: Annotated[str | None, Query(max_length=200), BUSQUEDA_SIN_NULOS] = None,
    skip: int = Query(default=0, ge=0, le=MAXIMO_SKIP),
    limit: int = Query(default=10, ge=1, le=100),
    sesion: Session = Depends(obtener_sesion),
):
    consulta = sesion.query(Libro).order_by(Libro.id)
    if autor_id is not None:
        consulta = consulta.filter_by(autor_id=autor_id)
    # Búsqueda parcial por título, sin distinguir mayúsculas ni acentos. Vacío o solo espacios = sin búsqueda.
    if titulo is not None and titulo.strip():
        consulta = consulta.filter(filtro_por_titulo(titulo.strip()))
    # Cuántos libros hay en total con estos filtros, para que el sitio sepa cuántas páginas hay.
    respuesta.headers[ENCABEZADO_TOTAL] = str(consulta.count())
    # El filtro va antes del recorte: la tanda se toma de los libros ya filtrados.
    return consulta.offset(skip).limit(limit).all()


@app.get("/libros/{libro_id}", response_model=LibroLeer)
def ver_libro(libro_id: int, sesion: Session = Depends(obtener_sesion)):
    return buscar_libro(libro_id, sesion)


@app.post("/libros", response_model=LibroGuardado, status_code=201, dependencies=gafete)
def crear_libro(datos: LibroCrear, sesion: Session = Depends(obtener_sesion)):
    revisar_referencias(datos, sesion)
    return Catalogo(sesion).agregar_libro(**datos.model_dump())


@app.put("/libros/{libro_id}", response_model=LibroGuardado, dependencies=gafete)
def actualizar_libro(libro_id: int, datos: LibrosActualizar, sesion: Session = Depends(obtener_sesion)):
    libro = buscar_libro(libro_id, sesion)
    revisar_referencias(datos, sesion)
    for campo, valor in datos.model_dump().items():
        setattr(libro, campo, valor)
    sesion.commit()
    return libro


def mensaje_libro_con_prestamos(libro_id: int, cuantos: int) -> str:
    """El 409 al borrar un libro que tiene préstamos (devueltos o no): «tiene 1 préstamo», «tiene 2 préstamos»."""
    return f"El libro {libro_id} tiene {cuantos} {'préstamo' if cuantos == 1 else 'préstamos'}"


@app.delete("/libros/{libro_id}", status_code=204, dependencies=gafete)
def borrar_libro(libro_id: int, sesion: Session = Depends(obtener_sesion)):
    libro = buscar_libro(libro_id, sesion)
    if libro.prestamos:
        raise HTTPException(status_code=409, detail=mensaje_libro_con_prestamos(libro_id, len(libro.prestamos)))
    sesion.delete(libro)
    sesion.commit()


# ---------- Recomendador del mostrador (app/ia.py) ----------

def obtener_recomendador():
    """La función que recomienda. Es una dependencia para que las pruebas la cambien por una falsa."""
    return ia.recomendar


@app.post("/recomendaciones", response_model=list[RecomendacionLeer], dependencies=gafete)
def recomendar_libros(
    datos: RecomendacionPedir,
    sesion: Session = Depends(obtener_sesion),
    recomendador=Depends(obtener_recomendador),
):
    libros = (
        sesion.query(Libro)
        .options(joinedload(Libro.autor), joinedload(Libro.editorial))
        .order_by(Libro.id)
        .all()
    )
    if not libros:
        raise HTTPException(status_code=404, detail="El catálogo está vacío: no hay libros que recomendar")

    catalogo = [
        {"id": libro.id, "nombre": libro.nombre, "autor": libro.autor.nombre, "editorial": libro.editorial.nombre}
        for libro in libros
    ]
    try:
        sugerencias = recomendador(datos.gusto, catalogo)
    except ErrorDelProveedorIA as error:
        raise HTTPException(status_code=error.codigo, detail=error.mensaje)

    # El modelo puede inventar ids o repetirlos: solo pasan los que existen, una vez, y máximo 3.
    nombres = {libro.id: libro.nombre for libro in libros}
    resultado = []
    for sugerencia in sugerencias:
        if sugerencia.libro_id in nombres and all(r.libro_id != sugerencia.libro_id for r in resultado):
            resultado.append(RecomendacionLeer(
                libro_id=sugerencia.libro_id, nombre=nombres[sugerencia.libro_id], motivo=sugerencia.motivo,
            ))
        if len(resultado) == ia.MAXIMO_RECOMENDACIONES:
            break
    return resultado


# El chat (app/chat.py) y los lectores y préstamos (app/rutas_prestamos.py). Van antes del montaje del front
# en "/", que atrapa todo lo que sigue.
app.include_router(chat.router)
app.include_router(rutas_prestamos.router)


# ---------- Portadas (Covers API de Open Library, con caché en disco) ----------

def obtener_buscador_de_portadas():
    """La función que trae portadas. Es una dependencia para que las pruebas no salgan a internet."""
    return portadas.obtener_portada


@app.get("/portadas/{isbn}", response_class=FileResponse)
def ver_portada(
    isbn: str,
    sesion: Session = Depends(obtener_sesion),
    buscador=Depends(obtener_buscador_de_portadas),
):
    # Es una ruta de def (no async): FastAPI la corre en otro hilo, así una descarga lenta
    # no detiene al resto de la API.
    # El catálogo guarda ISBN-13: un ISBN-10 se convierte para que también encuentre su libro.
    isbn = portadas.isbn_a_13(portadas.normalizar_isbn(isbn))
    # Solo se piden a Open Library los ISBN del catálogo: la API no es un proxy abierto.
    if not portadas.es_isbn(isbn) or sesion.query(Libro).filter_by(isbn=isbn).first() is None:
        raise HTTPException(status_code=404, detail=f"No hay ningún libro con el ISBN {isbn}")
    try:
        ruta = buscador(isbn)
    except ErrorAlDescargarPortada:
        raise HTTPException(status_code=502, detail="No se pudo descargar la portada de Open Library. Inténtalo más tarde.")
    if ruta is None:
        raise HTTPException(status_code=404, detail="Open Library no tiene portada para este libro")
    # El navegador también la guarda una semana: no la vuelve a pedir al cambiar de página.
    return FileResponse(ruta, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=604800"})


# El front (frontend/ en la raíz del repo) se sirve en "/". Va al final: un montaje en "/" atrapa
# todo lo que no coincidió con una ruta de arriba, así que las rutas de la API siempre ganan.
RUTA_FRONT = Path(__file__).resolve().parents[2] / "frontend"


class FrontSinCache(StaticFiles):
    """Sirve el front con Cache-Control: no-cache.

    El navegador puede guardar index.html, app.js y estilos.css, pero antes de usarlos pregunta si cambiaron
    (con el ETag, y si no cambiaron recibe un 304 sin cuerpo). Así, después de un cambio, nadie se queda
    con el app.js anterior.
    """

    async def get_response(self, path, scope):
        respuesta = await super().get_response(path, scope)
        respuesta.headers["Cache-Control"] = "no-cache"
        return respuesta


app.mount("/", FrontSinCache(directory=RUTA_FRONT, html=True), name="front")
