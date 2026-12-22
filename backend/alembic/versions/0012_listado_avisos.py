"""Campos del listado para los avisos y catálogos de cultivos y plagas (T-202 de la 008; R81, R87).

Vacía los productos y usos importados: `codigo_plaga` es obligatorio y solo lo trae el listado, así
que hay que volver a importarlo después de migrar (quickstart de la 008, «Preparación»). No toca
los productos del agricultor (tabla `producto`).

Revision ID: 0012_listado_avisos
Revises: 0011_consumo_consulta
Create Date: 2026-12-17
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0012_listado_avisos"
down_revision: str | None = "0011_consumo_consulta"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("DELETE FROM uso_autorizado")
    op.execute("DELETE FROM producto_autorizado")
    for tabla in ("cultivo_listado", "plaga_listado"):
        op.create_table(
            tabla,
            sa.Column("codigo", sa.Text(), primary_key=True),
            sa.Column("nombre", sa.Text(), nullable=False),
        )
    op.add_column("producto_autorizado", sa.Column("fecha_cancelacion", sa.Date(), nullable=True))
    op.alter_column("uso_autorizado", "agente", new_column_name="plaga")
    op.add_column(
        "uso_autorizado",
        sa.Column("codigo_plaga", sa.Text(), sa.ForeignKey("plaga_listado.codigo"), nullable=False),
    )
    op.add_column("uso_autorizado", sa.Column("dosis_min", sa.Numeric(12, 4), nullable=True))
    op.add_column("uso_autorizado", sa.Column("dosis_max", sa.Numeric(12, 4), nullable=True))
    for columna in ("unidad_dosis", "aplicaciones", "intervalo"):
        op.add_column("uso_autorizado", sa.Column(columna, sa.Text(), nullable=False))
    op.add_column(
        "uso_autorizado",
        sa.Column(
            "intervalo_min_dias",
            sa.SmallInteger(),
            sa.CheckConstraint("intervalo_min_dias > 0", name="uso_autorizado_intervalo_positivo"),
            nullable=True,
        ),
    )
    # Sustituye al índice (numero_registro, codigo_cultivo) de la 0010, que es su prefijo.
    op.drop_index("uso_autorizado_producto_cultivo_idx", table_name="uso_autorizado")
    op.create_index(
        "uso_autorizado_producto_cultivo_plaga_idx",
        "uso_autorizado",
        ["numero_registro", "codigo_cultivo", "codigo_plaga"],
    )


def downgrade() -> None:
    op.drop_index("uso_autorizado_producto_cultivo_plaga_idx", table_name="uso_autorizado")
    op.create_index(
        "uso_autorizado_producto_cultivo_idx",
        "uso_autorizado",
        ["numero_registro", "codigo_cultivo"],
    )
    for columna in (
        "intervalo_min_dias",
        "intervalo",
        "aplicaciones",
        "unidad_dosis",
        "dosis_max",
        "dosis_min",
        "codigo_plaga",
    ):
        op.drop_column("uso_autorizado", columna)
    op.alter_column("uso_autorizado", "plaga", new_column_name="agente")
    op.drop_column("producto_autorizado", "fecha_cancelacion")
    op.drop_table("plaga_listado")
    op.drop_table("cultivo_listado")
