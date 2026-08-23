"""add product categories and image_path

Revision ID: c5e8a2f30001
Revises: b1c4d2e0f001
Create Date: 2026-05-05 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'c5e8a2f30001'
down_revision = 'b1c4d2e0f001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'product_categories',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_product_categories_id', 'product_categories', ['id'])
    op.create_index('ix_product_categories_name', 'product_categories', ['name'], unique=True)

    op.create_table(
        'product_category_association',
        sa.Column('product_id', sa.Integer(), nullable=False),
        sa.Column('category_id', sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(['product_id'], ['products.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['category_id'], ['product_categories.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('product_id', 'category_id'),
    )

    op.add_column('products', sa.Column('image_path', sa.String(), nullable=True))


def downgrade() -> None:
    op.drop_column('products', 'image_path')
    op.drop_table('product_category_association')
    op.drop_index('ix_product_categories_name', table_name='product_categories')
    op.drop_index('ix_product_categories_id', table_name='product_categories')
    op.drop_table('product_categories')
