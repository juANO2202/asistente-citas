"""canal de WhatsApp: contacto en las conversaciones, numeros por negocio y mensajes recibidos

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-13
"""

import sqlalchemy as sa

from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "conversaciones",
        sa.Column("canal", sa.String(12), nullable=False, server_default="web"),
    )
    op.add_column("conversaciones", sa.Column("contacto", sa.String(32), nullable=True))
    op.add_column("conversaciones", sa.Column("contacto_nombre", sa.String(120), nullable=True))
    op.create_check_constraint(
        "ck_conversacion_canal", "conversaciones", "canal in ('web', 'whatsapp')"
    )
    op.create_index(
        "ix_conversaciones_contacto",
        "conversaciones",
        ["negocio_slug", "contacto", "actualizada_en"],
    )

    op.create_table(
        "canales_whatsapp",
        sa.Column("phone_number_id", sa.String(32), primary_key=True),
        sa.Column(
            "negocio_slug",
            sa.String(64),
            sa.ForeignKey("negocios.slug", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "creado_en", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_table(
        "whatsapp_recibidos",
        sa.Column("mensaje_id", sa.String(128), primary_key=True),
        sa.Column(
            "negocio_slug",
            sa.String(64),
            sa.ForeignKey("negocios.slug", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("contacto", sa.String(32), nullable=False),
        sa.Column("estado", sa.String(12), nullable=False, server_default="recibido"),
        sa.Column("error", sa.String(300), nullable=True),
        sa.Column(
            "creado_en", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            "estado in ('recibido', 'procesado', 'fallido', 'descartado')",
            name="ck_whatsapp_recibido_estado",
        ),
    )
    op.create_index(
        "ix_whatsapp_recibidos_contacto",
        "whatsapp_recibidos",
        ["negocio_slug", "contacto", "creado_en"],
    )


def downgrade() -> None:
    op.drop_index("ix_whatsapp_recibidos_contacto", table_name="whatsapp_recibidos")
    op.drop_table("whatsapp_recibidos")
    op.drop_table("canales_whatsapp")
    op.drop_index("ix_conversaciones_contacto", table_name="conversaciones")
    op.drop_constraint("ck_conversacion_canal", "conversaciones", type_="check")
    op.drop_column("conversaciones", "contacto_nombre")
    op.drop_column("conversaciones", "contacto")
    op.drop_column("conversaciones", "canal")
