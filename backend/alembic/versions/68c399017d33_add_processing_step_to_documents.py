"""add_processing_step_to_documents

Revision ID: 68c399017d33
Revises: add_structured_metadata_and_ner
Create Date: 2025-12-20 13:15:39.071227

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '68c399017d33'
down_revision: Union[str, None] = 'add_structured_metadata_and_ner'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add processing_step column to documents table
    op.add_column('documents', sa.Column('processing_step', sa.String(length=100), nullable=True))


def downgrade() -> None:
    # Remove processing_step column from documents table
    op.drop_column('documents', 'processing_step')
