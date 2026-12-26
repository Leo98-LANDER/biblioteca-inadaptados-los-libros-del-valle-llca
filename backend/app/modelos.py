from datetime import date

from app.basedatos import Base
from sqlalchemy import CheckConstraint, ForeignKey, Index, String, UniqueConstraint, exists, text
from sqlalchemy.orm import Mapped, column_property, mapped_column, relationship

# Los grados de un lector: los mismos valores que catalogo.NIVELES_DE_LECTURA.
GRADOS = ("Secundaria", "Preparatoria", "Universidad")



class Autor(Base):
    __tablename__ = "autores"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(100), unique=True)

    libros: Mapped[list["Libro"]] = relationship(
        back_populates="autor", order_by="Libro.id"
    )

    def __repr__(self):
        return f"<Autor {self.id}: {self.nombre}>"


class Editorial(Base):
    __tablename__ = "editoriales"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(100), unique=True)

    libros: Mapped[list["Libro"]] = relationship(
        back_populates="editorial", order_by="Libro.id"
    )

    def __repr__(self):
        return f"<Editorial {self.id}: {self.nombre}>"


class Libro(Base):
    __tablename__ = "libros"
    __table_args__ = (
        CheckConstraint(
            "(saga IS NULL AND numero_en_saga IS NULL) OR (saga IS NOT NULL AND numero_en_saga >= 1)",
            name="ck_libros_saga_completa",
        ),
        UniqueConstraint("saga", "numero_en_saga", name="uq_libros_saga_numero"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(200))
    autor_id: Mapped[int] = mapped_column(ForeignKey("autores.id"))
    editorial_id: Mapped[int] = mapped_column(ForeignKey("editoriales.id"))
    # Opcionales: los libros dados de alta desde el panel pueden no tenerlos.
    isbn: Mapped[str | None] = mapped_column(String(13), unique=True)
    categoria: Mapped[str | None] = mapped_column(String(30))
    nivel_lectura: Mapped[str | None] = mapped_column(String(20))
    # Opcionales y siempre juntos: "Narnia" y 3 = el tercer libro de Narnia.
    saga: Mapped[str | None] = mapped_column(String(100))
    numero_en_saga: Mapped[int | None]

    autor: Mapped["Autor"] = relationship(back_populates="libros")
    editorial: Mapped["Editorial"] = relationship(back_populates="libros")

    prestamos: Mapped[list["Prestamo"]] = relationship(
        back_populates="libro", order_by="Prestamo.id"
    )

    usuarios: Mapped[list["Usuario"]] = relationship(
        secondary="prestamos", back_populates="libros", viewonly=True
    )

    def mostrar(self):
        return {
            "id": self.id,
            "nombre": self.nombre,
            "autor": {"id": self.autor.id, "nombre": self.autor.nombre},
            "editorial": {"id": self.editorial.id, "nombre": self.editorial.nombre},
            "isbn": self.isbn,
            "categoria": self.categoria,
            "nivel_lectura": self.nivel_lectura,
        }

    def __repr__(self):
        return f"<Libro {self.id}: {self.nombre}>"


class Usuario(Base):
    """Un lector. En la API se llama "lector"; en la base, la tabla sigue siendo usuarios."""

    __tablename__ = "usuarios"
    __table_args__ = (
        CheckConstraint("grado IN (" + ", ".join(f"'{grado}'" for grado in GRADOS) + ")", name="ck_usuarios_grado"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(100))
    edad: Mapped[int]
    direccion: Mapped[str] = mapped_column(String(200))
    grado: Mapped[str | None] = mapped_column(String(20))

    prestamos: Mapped[list["Prestamo"]] = relationship(
        back_populates="usuario", order_by="Prestamo.id"
    )

    libros: Mapped[list["Libro"]] = relationship(
        secondary="prestamos", back_populates="usuarios", viewonly=True
    )

    def __repr__(self):
        return f"<Usuario {self.id}: {self.nombre}>"


class Prestamo(Base):
    __tablename__ = "prestamos"
    __table_args__ = (
        CheckConstraint("fecha_entrega >= fecha_inicio", name="ck_prestamos_entrega_despues_del_inicio"),
        CheckConstraint("fecha_devolucion >= fecha_inicio", name="ck_prestamos_devolucion_despues_del_inicio"),
        # Un libro solo puede tener un préstamo sin devolver: lo garantiza la base, aunque lleguen dos a la vez.
        Index(
            "uq_prestamos_libro_sin_devolver", "libro_id", unique=True,
            postgresql_where=text("fecha_devolucion IS NULL"),
        ),
        Index("ix_prestamos_usuario_id", "usuario_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    libro_id: Mapped[int] = mapped_column(ForeignKey("libros.id"))
    fecha_inicio: Mapped[date] = mapped_column(default=date.today)
    fecha_entrega: Mapped[date]
    # Vacía (None) = el libro no se ha devuelto.
    fecha_devolucion: Mapped[date | None]

    usuario: Mapped["Usuario"] = relationship(back_populates="prestamos")
    libro: Mapped["Libro"] = relationship(back_populates="prestamos")

    def __repr__(self):
        return f"<Prestamo usuario={self.usuario_id} libro={self.libro_id}>"


# Libro.disponible: True si el libro no tiene un préstamo sin devolver. Sale en la misma consulta que el libro
# (una subconsulta), así que una lista de libros no hace una consulta por cada uno. Va aquí porque necesita Prestamo.
# La subconsulta usa su propio alias de prestamos: así también funciona cuando el libro se carga junto con un préstamo.
_sin_devolver = Prestamo.__table__.alias("prestamos_sin_devolver")
Libro.disponible = column_property(
    ~exists()
    .where(_sin_devolver.c.libro_id == Libro.id, _sin_devolver.c.fecha_devolucion.is_(None))
    .correlate_except(_sin_devolver)
)


class Bibliotecario(Base):
    __tablename__ = "bibliotecarios"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(100))
    turno: Mapped[str] = mapped_column(String(20))
    correo: Mapped[str]=mapped_column(String(120), unique=True)
    contrasena_hash: Mapped[str] = mapped_column(String(80))

    def __repr__(self):
        return f"<Bibliotecario {self.id}:{self.correo}>"
