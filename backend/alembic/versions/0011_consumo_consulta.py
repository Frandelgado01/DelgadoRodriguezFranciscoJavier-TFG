"""Consumo de consultas: tabla consumo_consulta (T-120; REQ-36; research R26).

Revision ID: 0011_consumo_consulta
Revises: 0010_productos_autorizados
Create Date: 2026-12-09
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0011_consumo_consulta"
down_revision: str | None = "0010_productos_autorizados"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Solo el número de consultas y los tokens por cuenta y día: nunca el texto (REQ-35).
    op.create_table(
        "consumo_consulta",
        sa.Column(
            "usuario_id",
            sa.Uuid(),
            sa.ForeignKey("usuario.id", ondelete="RESTRICT"),
            primary_key=True,
        ),
        sa.Column("dia", sa.Date(), primary_key=True),
        sa.Column("consultas", sa.SmallInteger(), nullable=False),
        sa.Column("tokens_entrada", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("tokens_salida", sa.Integer(), nullable=False, server_default="0"),
        sa.CheckConstraint("consultas BETWEEN 0 AND 20", name="consumo_consulta_consultas_ck"),
        sa.CheckConstraint("tokens_entrada >= 0", name="consumo_consulta_tokens_entrada_ck"),
        sa.CheckConstraint("tokens_salida >= 0", name="consumo_consulta_tokens_salida_ck"),
    )


def downgrade() -> None:
    op.drop_table("consumo_consulta")
