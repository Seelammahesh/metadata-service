"""Initial migration - create datasets, columns, and lineage tables

Revision ID: 001
Revises:
Create Date: 2025-01-01 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create tables for datasets, columns, and lineage"""

    # Create datasets table
    op.create_table(
        'datasets',
        sa.Column('fqn', sa.String(255), primary_key=True),
        sa.Column('connection_name', sa.String(100), nullable=False),
        sa.Column('database_name', sa.String(100), nullable=False),
        sa.Column('schema_name', sa.String(100), nullable=False),
        sa.Column('table_name', sa.String(100), nullable=False),
        sa.Column('source_system', sa.String(50), nullable=False),
    )

    # Create indexes for efficient searching
    op.create_index('ix_datasets_fqn', 'datasets', ['fqn'])
    op.create_index('ix_datasets_connection_name', 'datasets', ['connection_name'])
    op.create_index('ix_datasets_database_name', 'datasets', ['database_name'])
    op.create_index('ix_datasets_schema_name', 'datasets', ['schema_name'])
    op.create_index('ix_datasets_table_name', 'datasets', ['table_name'])

    # Create dataset_columns table
    op.create_table(
        'dataset_columns',
        sa.Column('dataset_fqn', sa.String(255), nullable=False),
        sa.Column('column_name', sa.String(100), nullable=False),
        sa.Column('column_type', sa.String(100), nullable=False),
        sa.PrimaryKeyConstraint('dataset_fqn', 'column_name'),
        sa.ForeignKeyConstraint(['dataset_fqn'], ['datasets.fqn'], ondelete='CASCADE'),
    )

    # Create index for column name searching
    op.create_index('ix_dataset_columns_column_name', 'dataset_columns', ['column_name'])

    # Create lineage table
    op.create_table(
        'lineage',
        sa.Column('upstream_fqn', sa.String(255), nullable=False),
        sa.Column('downstream_fqn', sa.String(255), nullable=False),
        sa.PrimaryKeyConstraint('upstream_fqn', 'downstream_fqn'),
        sa.ForeignKeyConstraint(['upstream_fqn'], ['datasets.fqn'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['downstream_fqn'], ['datasets.fqn'], ondelete='CASCADE'),
    )

    # Create indexes for lineage queries
    op.create_index('idx_upstream_fqn', 'lineage', ['upstream_fqn'])
    op.create_index('idx_downstream_fqn', 'lineage', ['downstream_fqn'])


def downgrade() -> None:
    """Drop all tables"""
    op.drop_table('lineage')
    op.drop_table('dataset_columns')
    op.drop_table('datasets')
