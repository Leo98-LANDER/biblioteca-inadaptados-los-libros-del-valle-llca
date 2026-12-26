"""lectores, prestamos con devolucion y sagas

Revision ID: 1d4792b54cba
Revises: eaa9e6a143b3
Create Date: 2026-12-26 12:24:04.819300

Solo cambia el esquema. Todas las columnas nuevas son opcionales, así que los datos que ya había siguen sirviendo:
un préstamo sin fecha_devolucion cuenta como no devuelto.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '1d4792b54cba'
down_revision: Union[str, Sequence[str], None] = 'eaa9e6a143b3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Copia de catalogo.NIVELES_DE_LECTURA: una migración no importa el código de la app, que puede cambiar después.
GRADOS = ("Secundaria", "Preparatoria", "Universidad")


def upgrade() -> None:
    """Upgrade schema."""
    # El grado del lector (opcional).
    op.add_column('usuarios', sa.Column('grado', sa.String(length=20), nullable=True))
    op.create_check_constraint(
        'ck_usuarios_grado', 'usuarios', "grado IN (" + ", ".join(f"'{grado}'" for grado in GRADOS) + ")"
    )

    # Vacía = el libro no se ha devuelto.
    op.add_column('prestamos', sa.Column('fecha_devolucion', sa.Date(), nullable=True))
    op.create_check_constraint('ck_prestamos_entrega_despues_del_inicio', 'prestamos', 'fecha_entrega >= fecha_inicio')
    op.create_check_constraint(
        'ck_prestamos_devolucion_despues_del_inicio', 'prestamos', 'fecha_devolucion >= fecha_inicio'
    )
    # Un libro solo puede tener un préstamo sin devolver.
    op.create_index(
        'uq_prestamos_libro_sin_devolver', 'prestamos', ['libro_id'], unique=True,
        postgresql_where=sa.text('fecha_devolucion IS NULL'),
    )
    # Para contar rápido los préstamos de un lector.
    op.create_index('ix_prestamos_usuario_id', 'prestamos', ['usuario_id'])

    # Sagas: el nombre y el lugar del libro en ella. Van juntos: o los dos o ninguno.
    op.add_column('libros', sa.Column('saga', sa.String(length=100), nullable=True))
    op.add_column('libros', sa.Column('numero_en_saga', sa.Integer(), nullable=True))
    op.create_check_constraint(
        'ck_libros_saga_completa', 'libros',
        '(saga IS NULL AND numero_en_saga IS NULL) OR (saga IS NOT NULL AND numero_en_saga >= 1)',
    )
    op.create_unique_constraint('uq_libros_saga_numero', 'libros', ['saga', 'numero_en_saga'])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint('uq_libros_saga_numero', 'libros', type_='unique')
    op.drop_constraint('ck_libros_saga_completa', 'libros', type_='check')
    op.drop_column('libros', 'numero_en_saga')
    op.drop_column('libros', 'saga')

    op.drop_index('ix_prestamos_usuario_id', table_name='prestamos')
    op.drop_index('uq_prestamos_libro_sin_devolver', table_name='prestamos')
    op.drop_constraint('ck_prestamos_devolucion_despues_del_inicio', 'prestamos', type_='check')
    op.drop_constraint('ck_prestamos_entrega_despues_del_inicio', 'prestamos', type_='check')
    op.drop_column('prestamos', 'fecha_devolucion')

    op.drop_constraint('ck_usuarios_grado', 'usuarios', type_='check')
    op.drop_column('usuarios', 'grado')
