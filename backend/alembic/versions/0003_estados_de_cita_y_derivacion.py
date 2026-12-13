"""estados de cita y derivacion de conversaciones

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-13
"""

import sqlalchemy as sa

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Citas: estado, y la unicidad pasa a ignorar las canceladas.
    op.add_column(
        "citas",
        sa.Column("estado", sa.String(16), nullable=False, server_default="por_confirmar"),
    )
    op.create_check_constraint(
        "ck_cita_estado", "citas", "estado in ('por_confirmar', 'confirmada', 'cancelada')"
    )
    op.drop_constraint("uq_cita_horario", "citas", type_="unique")
    op.create_index(
        "uq_cita_horario",
        "citas",
        ["negocio_slug", "fecha", "hora"],
        unique=True,
        postgresql_where=sa.text("estado <> 'cancelada'"),
    )

    # Conversaciones: quién las atiende y por qué se derivaron.
    op.add_column(
        "conversaciones",
        sa.Column("estado", sa.String(12), nullable=False, server_default="ia"),
    )
    op.add_column(
        "conversaciones", sa.Column("derivada_en", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column("conversaciones", sa.Column("motivo_derivacion", sa.String(300), nullable=True))
    op.create_check_constraint(
        "ck_conversacion_estado", "conversaciones", "estado in ('ia', 'derivada')"
    )


def downgrade() -> None:
    op.drop_constraint("ck_conversacion_estado", "conversaciones", type_="check")
    op.drop_column("conversaciones", "motivo_derivacion")
    op.drop_column("conversaciones", "derivada_en")
    op.drop_column("conversaciones", "estado")

    op.drop_index("uq_cita_horario", table_name="citas")
    op.create_unique_constraint("uq_cita_horario", "citas", ["negocio_slug", "fecha", "hora"])
    op.drop_constraint("ck_cita_estado", "citas", type_="check")
    op.drop_column("citas", "estado")
