"""bandeja de conversaciones: mensajes del personal y conversaciones resueltas

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-13
"""

import sqlalchemy as sa

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("ck_conversacion_estado", "conversaciones", type_="check")
    op.create_check_constraint(
        "ck_conversacion_estado", "conversaciones", "estado in ('ia', 'derivada', 'resuelta')"
    )
    op.add_column(
        "conversaciones", sa.Column("resuelta_en", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "conversaciones",
        sa.Column(
            "resuelta_por_id",
            sa.Integer(),
            sa.ForeignKey("usuarios.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column(
        "mensajes",
        sa.Column(
            "autor_id",
            sa.Integer(),
            sa.ForeignKey("usuarios.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.alter_column("auditoria", "objeto", type_=sa.String(60), existing_nullable=False)


def downgrade() -> None:
    op.alter_column("auditoria", "objeto", type_=sa.String(40), existing_nullable=False)
    op.drop_column("mensajes", "autor_id")
    op.drop_column("conversaciones", "resuelta_por_id")
    op.drop_column("conversaciones", "resuelta_en")
    op.drop_constraint("ck_conversacion_estado", "conversaciones", type_="check")
    op.create_check_constraint(
        "ck_conversacion_estado", "conversaciones", "estado in ('ia', 'derivada')"
    )
