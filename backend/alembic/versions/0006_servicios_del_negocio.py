"""servicios estructurados del negocio, editables desde el panel

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-13
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    json = sa.JSON(none_as_null=True).with_variant(
        postgresql.JSONB(none_as_null=True), "postgresql"
    )
    op.add_column("negocios", sa.Column("servicios", json, nullable=False, server_default="[]"))


def downgrade() -> None:
    op.drop_column("negocios", "servicios")
