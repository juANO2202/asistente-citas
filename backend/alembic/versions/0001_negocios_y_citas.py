"""negocios y citas

Revision ID: 0001
Revises:
Create Date: 2026-12-13
"""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

JSON_FLEXIBLE = sa.JSON().with_variant(JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "negocios",
        sa.Column("slug", sa.String(64), primary_key=True),
        sa.Column("nombre", sa.String(120), nullable=False),
        sa.Column("rubro", sa.String(60), nullable=False),
        sa.Column("descripcion_asistente", sa.Text(), nullable=False),
        sa.Column("saludo", sa.Text(), nullable=False),
        sa.Column("sugerencias", JSON_FLEXIBLE, nullable=False),
        sa.Column("info", sa.Text(), nullable=False),
        sa.Column("duracion_min", sa.Integer(), nullable=False),
        sa.Column("horario", JSON_FLEXIBLE, nullable=False),
        sa.Column("reglas_extra", sa.Text(), nullable=False),
    )
    op.create_table(
        "citas",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "negocio_slug",
            sa.String(64),
            sa.ForeignKey("negocios.slug", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("nombre", sa.String(120), nullable=False),
        sa.Column("telefono", sa.String(30), nullable=False),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.Column("hora", sa.String(5), nullable=False),
        sa.Column("motivo", sa.String(300), nullable=False),
        sa.Column(
            "creada_en", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("negocio_slug", "fecha", "hora", name="uq_cita_horario"),
    )


def downgrade() -> None:
    op.drop_table("citas")
    op.drop_table("negocios")
