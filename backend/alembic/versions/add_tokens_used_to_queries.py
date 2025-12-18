"""add tokens_used to queries

Revision ID: add_tokens_used
Revises: 01380ff876e7
Create Date: 2025-12-15

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'add_tokens_used'
down_revision: Union[str, None] = '01380ff876e7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add tokens_used column to queries table
    op.add_column('queries', sa.Column('tokens_used', sa.Integer(), nullable=True))


def downgrade() -> None:
    # Remove tokens_used column from queries table
    op.drop_column('queries', 'tokens_used')
