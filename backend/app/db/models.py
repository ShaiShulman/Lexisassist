"""SQLAlchemy database models for LexisAssist2."""
import enum
import uuid
from datetime import datetime
from typing import List

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    String, Text, DateTime, Enum, Integer, Float, ForeignKey, Index, UniqueConstraint
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class ProcessingStatus(enum.Enum):
    """Document processing status."""
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    ERROR = "ERROR"


class Case(Base):
    """Litigation case model."""
    __tablename__ = "cases"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    # Relationships
    documents: Mapped[List["Document"]] = relationship(
        "Document", back_populates="case", cascade="all, delete-orphan"
    )
    queries: Mapped[List["Query"]] = relationship(
        "Query", back_populates="case", cascade="all, delete-orphan"
    )


class Document(Base):
    """Document model."""
    __tablename__ = "documents"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    case_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False
    )
    original_filename: Mapped[str] = mapped_column(String(500), nullable=False)
    storage_path: Mapped[str] = mapped_column(String(1000), nullable=False)
    file_type: Mapped[str] = mapped_column(String(50), nullable=False)  # pdf, docx, xlsx
    hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    processing_status: Mapped[ProcessingStatus] = mapped_column(
        Enum(ProcessingStatus), default=ProcessingStatus.PENDING, nullable=False
    )
    processing_step: Mapped[str | None] = mapped_column(
        String(100), nullable=True
    )  # Current processing step (e.g., "Extracting text", "Running OCR", "Extracting entities")
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    # Relationships
    case: Mapped["Case"] = relationship("Case", back_populates="documents")
    summary: Mapped["DocumentSummary"] = relationship(
        "DocumentSummary", back_populates="document", uselist=False, cascade="all, delete-orphan"
    )
    paragraphs: Mapped[List["Paragraph"]] = relationship(
        "Paragraph", back_populates="document", cascade="all, delete-orphan"
    )
    entities: Mapped[List["DocumentEntity"]] = relationship(
        "DocumentEntity", back_populates="document", cascade="all, delete-orphan"
    )
    citations: Mapped[List["QueryCitation"]] = relationship(
        "QueryCitation", back_populates="document", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("idx_document_case_id", "case_id"),
        Index("idx_document_status", "processing_status"),
    )


class DocumentSummary(Base):
    """Document summary with structured metadata and embedding for hybrid search."""
    __tablename__ = "document_summaries"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False, unique=True
    )
    # Structured metadata fields
    document_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[str] = mapped_column(String(500), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    # Embedding for description-based search
    embedding: Mapped[Vector] = mapped_column(Vector(1536), nullable=False)
    model: Mapped[str] = mapped_column(String(100), nullable=False, default="gpt-4o")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )

    # Relationships
    document: Mapped["Document"] = relationship("Document", back_populates="summary")

    __table_args__ = (
        Index(
            "idx_document_summary_embedding",
            "embedding",
            postgresql_using="ivfflat",
            postgresql_with={"lists": 100},
            postgresql_ops={"embedding": "vector_cosine_ops"}
        ),
    )


class Paragraph(Base):
    """Paragraph/chunk from document with embedding."""
    __tablename__ = "paragraphs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False
    )
    paragraph_index: Mapped[int] = mapped_column(Integer, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    page_number: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Bounding box coordinates in PDF points (72 DPI)
    bbox_x0: Mapped[float | None] = mapped_column(Float, nullable=True)  # Left edge
    bbox_y0: Mapped[float | None] = mapped_column(Float, nullable=True)  # Bottom edge
    bbox_x1: Mapped[float | None] = mapped_column(Float, nullable=True)  # Right edge
    bbox_y1: Mapped[float | None] = mapped_column(Float, nullable=True)  # Top edge
    page_width: Mapped[float | None] = mapped_column(Float, nullable=True)  # For normalization
    page_height: Mapped[float | None] = mapped_column(Float, nullable=True)  # For normalization

    embedding: Mapped[Vector] = mapped_column(Vector(1536), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )

    # Relationships
    document: Mapped["Document"] = relationship("Document", back_populates="paragraphs")
    citations: Mapped[List["QueryCitation"]] = relationship(
        "QueryCitation", back_populates="paragraph", cascade="all, delete-orphan"
    )
    entities: Mapped[List["ParagraphEntity"]] = relationship(
        "ParagraphEntity", back_populates="paragraph", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("idx_paragraph_document_id", "document_id"),
        Index("idx_paragraph_document_index", "document_id", "paragraph_index"),
        Index(
            "idx_paragraph_embedding",
            "embedding",
            postgresql_using="ivfflat",
            postgresql_with={"lists": 100},
            postgresql_ops={"embedding": "vector_cosine_ops"}
        ),
        UniqueConstraint("document_id", "paragraph_index", name="uq_document_paragraph"),
    )


class DocumentEntity(Base):
    """Named entities extracted from documents."""
    __tablename__ = "document_entities"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False
    )
    entity_text: Mapped[str] = mapped_column(String(255), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False)  # PERSON, ORG
    frequency: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )

    # Relationships
    document: Mapped["Document"] = relationship("Document", back_populates="entities")

    __table_args__ = (
        Index("idx_document_entity_document_id", "document_id"),
        UniqueConstraint("document_id", "entity_text", "entity_type", name="uq_document_entity"),
    )


class ParagraphEntity(Base):
    """Named entities extracted from paragraphs."""
    __tablename__ = "paragraph_entities"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    paragraph_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("paragraphs.id", ondelete="CASCADE"), nullable=False
    )
    entity_text: Mapped[str] = mapped_column(String(255), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False)  # PERSON, ORG
    frequency: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )

    # Relationships
    paragraph: Mapped["Paragraph"] = relationship("Paragraph", back_populates="entities")

    __table_args__ = (
        Index("idx_paragraph_entity_paragraph_id", "paragraph_id"),
        UniqueConstraint("paragraph_id", "entity_text", "entity_type", name="uq_paragraph_entity"),
    )


class Query(Base):
    """Q&A query with answer."""
    __tablename__ = "queries"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    case_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False
    )
    question: Mapped[str] = mapped_column(Text, nullable=False)
    answer: Mapped[str] = mapped_column(Text, nullable=False)
    model: Mapped[str] = mapped_column(String(100), nullable=False, default="gpt-4o")
    tokens_used: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )

    # Relationships
    case: Mapped["Case"] = relationship("Case", back_populates="queries")
    citations: Mapped[List["QueryCitation"]] = relationship(
        "QueryCitation", back_populates="query", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("idx_query_case_id", "case_id"),
        Index("idx_query_created_at", "created_at"),
    )


class QueryCitation(Base):
    """Citation linking query answer to specific paragraph."""
    __tablename__ = "query_citations"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    query_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("queries.id", ondelete="CASCADE"), nullable=False
    )
    document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False
    )
    paragraph_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("paragraphs.id", ondelete="CASCADE"), nullable=False
    )
    similarity_score: Mapped[float] = mapped_column(Float, nullable=False)
    citation_order: Mapped[int] = mapped_column(Integer, nullable=False)

    # Relationships
    query: Mapped["Query"] = relationship("Query", back_populates="citations")
    document: Mapped["Document"] = relationship("Document", back_populates="citations")
    paragraph: Mapped["Paragraph"] = relationship("Paragraph", back_populates="citations")

    __table_args__ = (
        Index("idx_citation_query_id", "query_id"),
        Index("idx_citation_paragraph_id", "paragraph_id"),
    )
