"""add_paragraph_bounding_boxes

Revision ID: 39ff0f24e187
Revises: 68c399017d33
Create Date: 2025-12-21 23:05:15.474157

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '39ff0f24e187'
down_revision: Union[str, None] = '68c399017d33'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add bounding box coordinate columns to paragraphs table
    op.add_column('paragraphs', sa.Column('bbox_x0', sa.Float(), nullable=True))
    op.add_column('paragraphs', sa.Column('bbox_y0', sa.Float(), nullable=True))
    op.add_column('paragraphs', sa.Column('bbox_x1', sa.Float(), nullable=True))
    op.add_column('paragraphs', sa.Column('bbox_y1', sa.Float(), nullable=True))
    op.add_column('paragraphs', sa.Column('page_width', sa.Float(), nullable=True))
    op.add_column('paragraphs', sa.Column('page_height', sa.Float(), nullable=True))


def downgrade() -> None:
    # Remove bounding box coordinate columns from paragraphs table
    op.drop_column('paragraphs', 'page_height')
    op.drop_column('paragraphs', 'page_width')
    op.drop_column('paragraphs', 'bbox_y1')
    op.drop_column('paragraphs', 'bbox_x1')
    op.drop_column('paragraphs', 'bbox_y0')
    op.drop_column('paragraphs', 'bbox_x0')
