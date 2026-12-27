"""customers add sector column

Revision ID: 0002_customer_sector
Revises: 0001_initial
Create Date: 2026-12-22
"""
from alembic import op
import sqlalchemy as sa


revision = '0002_customer_sector'
down_revision = '0001_initial'
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('customers', schema=None) as batch_op:
        batch_op.add_column(sa.Column('sector', sa.String(length=20), nullable=False, server_default=''))
        batch_op.create_index(batch_op.f('ix_customers_sector'), ['sector'], unique=False)


def downgrade() -> None:
    with op.batch_alter_table('customers', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_customers_sector'))
        batch_op.drop_column('sector')