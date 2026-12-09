from app.basedatos import Sesion
from app.catalogo import Catalogo
from app.config import obtener_configuracion
from app.modelos import Autor, Bibliotecario, Editorial
from app.seguridad import hashear


def sembrar(sesion) -> bool:
    """Siembra autores, editoriales, libros y a Ximena. Si ya hay libros, no hace nada.

    Devuelve True si sembró y False si la base ya tenía datos.
    """
    catalogo = Catalogo(sesion)
    if catalogo.total_libros() > 0:
        return False

    configuracion = obtener_configuracion()
    rulfo = Autor(nombre="Juan Rulfo")
    garro = Autor(nombre="Elena Garro")
    fce = Editorial(nombre="Fondo de Cultura Económica")
    mortiz = Editorial(nombre="Joaquín Mortiz")
    ximena = Bibliotecario(
        nombre="Ximena Ruvalcaba",
        turno="matutino",
        correo=configuracion.correo_bibliotecaria,
        contrasena_hash=hashear(configuracion.contrasena_bibliotecaria.get_secret_value()),
    )
    sesion.add_all([rulfo, garro, fce, mortiz, ximena])
    sesion.commit()

    catalogo.agregar_libro("Pedro Páramo", rulfo.id, fce.id)
    catalogo.agregar_libro("El llano en llamas", rulfo.id, fce.id)
    catalogo.agregar_libro("Los recuerdos del porvenir", garro.id, mortiz.id)
    return True


if __name__ == "__main__":
    with Sesion() as sesion:
        if sembrar(sesion):
            print("Siembra lista.")
        else:
            print("Ya hay libros en la base; no se volvió a sembrar.")
        print("Libros en el catálogo:", Catalogo(sesion).total_libros())
