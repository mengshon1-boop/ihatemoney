"""add external_id field to bill

Revision ID: add_external_id_to_bill
Revises: 06884b17c50f
Create Date: 2026-04-26 12:00:00.000000

"""

# revision identifiers, used by Alembic.
revision = "add_external_id_to_bill"
down_revision = "06884b17c50f"

from alembic import op
import sqlalchemy as sa


def upgrade():
    op.add_column("bill", sa.Column("external_id", sa.String(length=255), nullable=True))
    op.add_column("bill_version", sa.Column("external_id", sa.String(length=255), nullable=True))


def downgrade():
    op.drop_column("bill", "external_id")
    op.drop_column("bill_version", "external_id")
