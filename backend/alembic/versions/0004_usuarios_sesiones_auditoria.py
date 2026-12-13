"""usuarios, sesiones y auditoria

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-13
"""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

JSON_FLEXIBLE = sa.JSON(none_as_null=True).with_variant(JSONB(none_as_null=True), "postgresql")


def upgrade() -> None:
    op.create_table(
        "usuarios",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "negocio_slug",
            sa.String(64),
            sa.ForeignKey("negocios.slug", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("email", sa.String(254), nullable=False, unique=True),
        sa.Column("nombre", sa.String(120), nullable=False),
        sa.Column("rol", sa.String(12), nullable=False),
        sa.Column("clave_hash", sa.String(255), nullable=False),
        sa.Column("activo", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("intentos_fallidos", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("bloqueado_hasta", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "creado_en", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("ultimo_acceso", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("rol in ('personal', 'admin', 'superadmin')", name="ck_usuario_rol"),
        sa.CheckConstraint(
            "(rol = 'superadmin') = (negocio_slug is null)", name="ck_usuario_negocio_segun_rol"
        ),
    )
    op.create_table(
        "sesiones",
        sa.Column("token_hash", sa.String(64), primary_key=True),
        sa.Column(
            "usuario_id",
            sa.Integer(),
            sa.ForeignKey("usuarios.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "creada_en", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("expira_en", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "auditoria",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("negocio_slug", sa.String(64), nullable=True),
        sa.Column(
            "usuario_id",
            sa.Integer(),
            sa.ForeignKey("usuarios.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("accion", sa.String(40), nullable=False),
        sa.Column("objeto", sa.String(40), nullable=False),
        sa.Column("detalle", JSON_FLEXIBLE, nullable=True),
        sa.Column(
            "creada_en", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_auditoria_negocio_fecha", "auditoria", ["negocio_slug", "creada_en"])


def downgrade() -> None:
    op.drop_index("ix_auditoria_negocio_fecha", table_name="auditoria")
    op.drop_table("auditoria")
    op.drop_table("sesiones")
    op.drop_table("usuarios")
