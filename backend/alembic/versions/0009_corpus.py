"""Corpus de normativa: extensiones vector y unaccent, tablas norma y fragmento (T-108; REQ-42).

Revision ID: 0009_corpus
Revises: 0008_indices_tratamiento
Create Date: 2026-12-02
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

revision: str = "0009_corpus"
down_revision: str | None = "0008_indices_tratamiento"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # pgvector ya está en la imagen de la base de datos; unaccent es de contrib (R27, productos).
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("CREATE EXTENSION IF NOT EXISTS unaccent")
    op.create_table(
        "norma",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("titulo_corto", sa.Text(), nullable=False),
        sa.Column("titulo", sa.Text(), nullable=False),
        sa.Column("ambito", sa.Text(), nullable=False),
        sa.Column("organismo", sa.Text(), nullable=False),
        sa.Column("url_oficial", sa.Text(), nullable=False),
        sa.Column("fecha_actualizacion", sa.Date(), nullable=False),
        sa.Column("fecha_carga", sa.Date(), nullable=False),
        sa.Column("huella", sa.Text(), nullable=False),
        sa.Column("nota_cobertura", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "ambito IN ('europeo', 'estatal', 'autonomico')", name="norma_ambito_check"
        ),
    )
    # Sin índice en vector: búsqueda exacta (R23). GIN en la columna de texto generada.
    op.create_table(
        "fragmento",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "norma_id",
            sa.Text(),
            sa.ForeignKey("norma.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("unidad", sa.Text(), nullable=False),
        sa.Column("apartado", sa.Text(), nullable=True),
        sa.Column("orden", sa.Integer(), nullable=False),
        sa.Column("titulo", sa.Text(), nullable=False),
        sa.Column("texto", sa.Text(), nullable=False),
        sa.Column("fecha_vigencia", sa.Date(), nullable=False),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("vector", Vector(768), nullable=False),
        sa.Column(
            "busqueda",
            postgresql.TSVECTOR(),
            sa.Computed("to_tsvector('spanish', titulo || ' ' || texto)", persisted=True),
        ),
        sa.CheckConstraint("orden >= 1", name="fragmento_orden_check"),
        sa.CheckConstraint("btrim(texto) <> ''", name="fragmento_texto_check"),
        sa.UniqueConstraint("norma_id", "orden", name="fragmento_norma_orden_key"),
    )
    op.create_index("fragmento_busqueda_idx", "fragmento", ["busqueda"], postgresql_using="gin")


def downgrade() -> None:
    op.drop_table("fragmento")
    op.drop_table("norma")
    op.execute("DROP EXTENSION IF EXISTS unaccent")
    op.execute("DROP EXTENSION IF EXISTS vector")
