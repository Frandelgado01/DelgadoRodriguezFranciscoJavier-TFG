"""Productos autorizados: tablas producto_autorizado y uso_autorizado (T-129; REQ-40, REQ-41).

Revision ID: 0010_productos_autorizados
Revises: 0009_corpus
Create Date: 2026-12-09
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0010_productos_autorizados"
down_revision: str | None = "0009_corpus"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "producto_autorizado",
        sa.Column("numero_registro", sa.Text(), primary_key=True),
        sa.Column("nombre", sa.Text(), nullable=False),
        sa.Column("titular", sa.Text(), nullable=True),
        sa.Column("formulado", sa.Text(), nullable=True),
        sa.Column("estado", sa.Text(), nullable=False),
        sa.Column("fecha_caducidad", sa.Date(), nullable=True),
        sa.Column("condicionamiento", sa.Text(), nullable=True),
        sa.Column("fecha_listado", sa.Date(), nullable=False),
    )
    # Sin columna numérica del plazo: no se calcula con él (REQ-40).
    op.create_table(
        "uso_autorizado",
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column(
            "numero_registro",
            sa.Text(),
            sa.ForeignKey("producto_autorizado.numero_registro", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("codigo_cultivo", sa.Text(), nullable=False),
        sa.Column("cultivo", sa.Text(), nullable=False),
        sa.Column("agente", sa.Text(), nullable=True),
        sa.Column("plazo_seguridad", sa.Text(), nullable=False),
        sa.Column("condicionamiento", sa.Text(), nullable=True),
        sa.Column("sistema_cultivo", sa.Text(), nullable=True),
        sa.Column("ambito", sa.Text(), nullable=True),
        sa.Column("tipo_usuario", sa.Text(), nullable=True),
    )
    op.create_index(
        "uso_autorizado_producto_cultivo_idx",
        "uso_autorizado",
        ["numero_registro", "codigo_cultivo"],
    )


def downgrade() -> None:
    op.drop_table("uso_autorizado")
    op.drop_table("producto_autorizado")
