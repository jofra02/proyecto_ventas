"""add supplier_name snapshot to stock_movements

Revision ID: b1c4d2e0f001
Revises: 4a1af5f5ea87
Create Date: 2026-05-04 21:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'b1c4d2e0f001'
down_revision = '4a1af5f5ea87'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Add nullable snapshot column
    op.add_column(
        'stock_movements',
        sa.Column('supplier_name', sa.String(length=255), nullable=True),
    )

    # Backfill existing rows. Use a SQLite-compatible correlated subquery
    # that PostgreSQL also accepts.
    op.execute(
        "UPDATE stock_movements "
        "SET supplier_name = (SELECT name FROM suppliers WHERE suppliers.id = stock_movements.supplier_id) "
        "WHERE supplier_id IS NOT NULL"
    )


def downgrade() -> None:
    op.drop_column('stock_movements', 'supplier_name')
