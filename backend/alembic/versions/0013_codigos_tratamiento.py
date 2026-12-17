"""Cultivo y plaga del listado en el tratamiento (T-206 de la 008; REQ-91; data-model de la 008).

Las columnas admiten NULL: los tratamientos anteriores no las tienen. La API exige el cultivo de
cada parcela nueva; la plaga es opcional («otra»). Claves RESTRICT, como las demás del tratamiento:
la importación no borra un código que use un tratamiento.

Revision ID: 0013_codigos_tratamiento
Revises: 0012_listado_avisos
Create Date: 2026-12-17
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0013_codigos_tratamiento"
down_revision: str | None = "0012_listado_avisos"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "tratamiento_parcela",
        sa.Column(
            "codigo_cultivo",
            sa.Text(),
            sa.ForeignKey("cultivo_listado.codigo", ondelete="RESTRICT"),
            nullable=True,
        ),
    )
    op.add_column(
        "tratamiento",
        sa.Column(
            "codigo_plaga",
            sa.Text(),
            sa.ForeignKey("plaga_listado.codigo", ondelete="RESTRICT"),
            nullable=True,
        ),
    )


def downgrade() -> None:
    op.drop_column("tratamiento", "codigo_plaga")
    op.drop_column("tratamiento_parcela", "codigo_cultivo")
