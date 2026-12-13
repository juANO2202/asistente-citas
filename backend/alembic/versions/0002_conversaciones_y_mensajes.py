"""conversaciones y mensajes

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-13
"""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

JSON_FLEXIBLE = sa.JSON().with_variant(JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "conversaciones",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column(
            "negocio_slug",
            sa.String(64),
            sa.ForeignKey("negocios.slug", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "creada_en", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "actualizada_en",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_conversaciones_negocio_actividad", "conversaciones", ["negocio_slug", "actualizada_en"]
    )
    op.create_table(
        "mensajes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "conversacion_id",
            sa.String(64),
            sa.ForeignKey("conversaciones.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("orden", sa.Integer(), nullable=False),
        sa.Column("rol", sa.String(12), nullable=False),
        sa.Column("texto", sa.Text(), nullable=False),
        sa.Column("llamadas", JSON_FLEXIBLE, nullable=True),
        sa.Column("resultados", JSON_FLEXIBLE, nullable=True),
        sa.Column("crudo", JSON_FLEXIBLE, nullable=True),
        sa.Column(
            "creado_en", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("conversacion_id", "orden", name="uq_mensaje_orden"),
    )


def downgrade() -> None:
    op.drop_table("mensajes")
    op.drop_index("ix_conversaciones_negocio_actividad", table_name="conversaciones")
    op.drop_table("conversaciones")
