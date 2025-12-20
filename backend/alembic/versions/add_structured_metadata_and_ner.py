"""Add structured metadata and NER entities

Revision ID: add_structured_metadata_and_ner
Revises: add_tokens_used
Create Date: 2025-12-19 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'add_structured_metadata_and_ner'
down_revision: Union[str, None] = 'add_tokens_used'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ### Modify document_summaries table ###
    # Add new structured metadata columns
    op.add_column('document_summaries', sa.Column('document_date', sa.DateTime(), nullable=True))
    op.add_column('document_summaries', sa.Column('title', sa.String(length=500), nullable=True))
    op.add_column('document_summaries', sa.Column('description', sa.String(length=500), nullable=True))
    op.add_column('document_summaries', sa.Column('summary', sa.Text(), nullable=True))

    # Copy data from summary_text to summary (in case there's existing data)
    op.execute("UPDATE document_summaries SET summary = summary_text WHERE summary_text IS NOT NULL")

    # Set default values for title and description where they're null
    op.execute("UPDATE document_summaries SET title = 'Untitled Document' WHERE title IS NULL")
    op.execute("UPDATE document_summaries SET description = 'No description available' WHERE description IS NULL")

    # Drop old summary_text column
    op.drop_column('document_summaries', 'summary_text')

    # Make the new columns non-nullable after setting defaults
    op.alter_column('document_summaries', 'title', nullable=False)
    op.alter_column('document_summaries', 'description', nullable=False)
    op.alter_column('document_summaries', 'summary', nullable=False)

    # ### Create document_entities table ###
    op.create_table('document_entities',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('document_id', sa.UUID(), nullable=False),
        sa.Column('entity_text', sa.String(length=255), nullable=False),
        sa.Column('entity_type', sa.String(length=50), nullable=False),
        sa.Column('frequency', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['document_id'], ['documents.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('document_id', 'entity_text', 'entity_type', name='uq_document_entity')
    )
    op.create_index('idx_document_entity_document_id', 'document_entities', ['document_id'], unique=False)

    # ### Create paragraph_entities table ###
    op.create_table('paragraph_entities',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('paragraph_id', sa.UUID(), nullable=False),
        sa.Column('entity_text', sa.String(length=255), nullable=False),
        sa.Column('entity_type', sa.String(length=50), nullable=False),
        sa.Column('frequency', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['paragraph_id'], ['paragraphs.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('paragraph_id', 'entity_text', 'entity_type', name='uq_paragraph_entity')
    )
    op.create_index('idx_paragraph_entity_paragraph_id', 'paragraph_entities', ['paragraph_id'], unique=False)


def downgrade() -> None:
    # ### Drop new tables ###
    op.drop_index('idx_paragraph_entity_paragraph_id', table_name='paragraph_entities')
    op.drop_table('paragraph_entities')
    op.drop_index('idx_document_entity_document_id', table_name='document_entities')
    op.drop_table('document_entities')

    # ### Revert document_summaries table ###
    # Add back summary_text column
    op.add_column('document_summaries', sa.Column('summary_text', sa.Text(), nullable=True))

    # Copy data from summary to summary_text
    op.execute("UPDATE document_summaries SET summary_text = summary WHERE summary IS NOT NULL")

    # Make summary_text non-nullable
    op.alter_column('document_summaries', 'summary_text', nullable=False)

    # Drop new columns
    op.drop_column('document_summaries', 'summary')
    op.drop_column('document_summaries', 'description')
    op.drop_column('document_summaries', 'title')
    op.drop_column('document_summaries', 'document_date')
