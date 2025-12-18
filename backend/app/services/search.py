"""Hybrid search service for document summaries and paragraphs."""
import logging
from typing import List
from uuid import UUID
from dataclasses import dataclass

from sqlalchemy.orm import Session
from sqlalchemy import select

from app.db.models import DocumentSummary, Paragraph, Document
from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


@dataclass
class SummarySearchResult:
    """Result from summary search."""
    document_id: UUID
    document_filename: str
    summary_text: str
    score: float


@dataclass
class ParagraphSearchResult:
    """Result from paragraph search."""
    paragraph_id: UUID
    document_id: UUID
    document_filename: str
    paragraph_index: int
    text: str
    page_number: int | None
    score: float


class SearchService:
    """Service for vector search across summaries and paragraphs."""

    def search_summaries(
        self,
        case_id: UUID,
        query_embedding: List[float],
        top_k: int,
        db: Session
    ) -> List[SummarySearchResult]:
        """
        Search document summaries using vector similarity.

        Args:
            case_id: Case UUID to search within
            query_embedding: Query vector
            top_k: Number of results to return
            db: Database session

        Returns:
            List of summary search results ordered by similarity
        """
        # Use pgvector cosine distance operator (<->)
        # Lower distance = higher similarity
        stmt = (
            select(
                DocumentSummary.document_id,
                Document.original_filename,
                DocumentSummary.summary_text,
                DocumentSummary.embedding.cosine_distance(query_embedding).label('distance')
            )
            .join(Document, DocumentSummary.document_id == Document.id)
            .where(Document.case_id == case_id)
            .order_by('distance')
            .limit(top_k)
        )

        results = db.execute(stmt).all()

        # Convert distance to similarity score (1 - distance for cosine)
        search_results = [
            SummarySearchResult(
                document_id=row.document_id,
                document_filename=row.original_filename,
                summary_text=row.summary_text,
                score=1.0 - row.distance  # Convert distance to similarity
            )
            for row in results
        ]

        logger.info(
            f"Found {len(search_results)} summary results for case {case_id}"
        )

        # Detailed logging for PARTIAL mode
        if settings.logging_level.upper() == "PARTIAL":
            logger.info("=" * 80)
            logger.info("DOCUMENT EVALUATION (Summary Search)")
            logger.info("=" * 80)
            for i, result in enumerate(search_results, 1):
                logger.info(
                    f"  [{i}] {result.document_filename}\n"
                    f"      Document ID: {result.document_id}\n"
                    f"      Similarity Score: {result.score:.4f}"
                )
            logger.info("=" * 80)

        return search_results

    def search_paragraphs(
        self,
        document_ids: List[UUID],
        query_embedding: List[float],
        top_k: int,
        db: Session
    ) -> List[ParagraphSearchResult]:
        """
        Search paragraphs within specific documents using vector similarity.

        Args:
            document_ids: List of document UUIDs to search within
            query_embedding: Query vector
            top_k: Number of results to return
            db: Database session

        Returns:
            List of paragraph search results ordered by similarity
        """
        if not document_ids:
            return []

        # Use pgvector cosine distance operator
        stmt = (
            select(
                Paragraph.id,
                Paragraph.document_id,
                Document.original_filename,
                Paragraph.paragraph_index,
                Paragraph.text,
                Paragraph.page_number,
                Paragraph.embedding.cosine_distance(query_embedding).label('distance')
            )
            .join(Document, Paragraph.document_id == Document.id)
            .where(Paragraph.document_id.in_(document_ids))
            .order_by('distance')
            .limit(top_k)
        )

        results = db.execute(stmt).all()

        # Convert to search results
        search_results = [
            ParagraphSearchResult(
                paragraph_id=row.id,
                document_id=row.document_id,
                document_filename=row.original_filename,
                paragraph_index=row.paragraph_index,
                text=row.text,
                page_number=row.page_number,
                score=1.0 - row.distance  # Convert distance to similarity
            )
            for row in results
        ]

        logger.info(
            f"Found {len(search_results)} paragraph results across {len(document_ids)} documents"
        )

        # Detailed logging for PARTIAL mode
        if settings.logging_level.upper() == "PARTIAL":
            logger.info("=" * 80)
            logger.info("CHUNK EVALUATION (Paragraph Search)")
            logger.info("=" * 80)
            for i, result in enumerate(search_results, 1):
                # Truncate text for display
                text_preview = result.text[:100] + "..." if len(result.text) > 100 else result.text
                logger.info(
                    f"  [{i}] Document: {result.document_filename}, ¶{result.paragraph_index}\n"
                    f"      Chunk ID: {result.paragraph_id}\n"
                    f"      Page: {result.page_number or 'Unknown'}\n"
                    f"      Similarity Score: {result.score:.4f}\n"
                    f"      Text Preview: {text_preview}"
                )
            logger.info("=" * 80)

        return search_results

    def _get_all_paragraphs_with_scores(
        self,
        document_ids: List[UUID],
        query_embedding: List[float],
        db: Session
    ) -> List[ParagraphSearchResult]:
        """
        Get ALL paragraphs from documents with their similarity scores (no limit).
        Used for detailed logging to show full picture of paragraph distribution.
        """
        if not document_ids:
            return []

        stmt = (
            select(
                Paragraph.id,
                Paragraph.document_id,
                Document.original_filename,
                Paragraph.paragraph_index,
                Paragraph.text,
                Paragraph.page_number,
                Paragraph.embedding.cosine_distance(query_embedding).label('distance')
            )
            .join(Document, Paragraph.document_id == Document.id)
            .where(Paragraph.document_id.in_(document_ids))
            .order_by('distance')  # Sorted by similarity
        )

        results = db.execute(stmt).all()

        return [
            ParagraphSearchResult(
                paragraph_id=row.id,
                document_id=row.document_id,
                document_filename=row.original_filename,
                paragraph_index=row.paragraph_index,
                text=row.text,
                page_number=row.page_number,
                score=1.0 - row.distance
            )
            for row in results
        ]

    def hybrid_search(
        self,
        case_id: UUID,
        query_embedding: List[float],
        top_k_summaries: int,
        top_k_paragraphs: int,
        db: Session
    ) -> tuple[List[SummarySearchResult], List[ParagraphSearchResult]]:
        """
        Perform hybrid search: first find relevant documents via summaries,
        then search paragraphs within those documents.

        Args:
            case_id: Case UUID to search within
            query_embedding: Query vector
            top_k_summaries: Number of document summaries to retrieve
            top_k_paragraphs: Number of paragraphs to retrieve from matched documents
            db: Database session

        Returns:
            Tuple of (summary_results, paragraph_results)
        """
        logger.info(
            f"Hybrid search for case {case_id}: "
            f"top_{top_k_summaries} summaries, top_{top_k_paragraphs} paragraphs"
        )

        # Step 1: Search summaries to find relevant documents
        summary_results = self.search_summaries(
            case_id=case_id,
            query_embedding=query_embedding,
            top_k=top_k_summaries,
            db=db
        )

        if not summary_results:
            logger.warning(f"No summary results found for case {case_id}")
            return [], []

        # Step 2: Extract document IDs from summary results
        document_ids = [result.document_id for result in summary_results]

        # Step 3: Search paragraphs within those documents
        paragraph_results = self.search_paragraphs(
            document_ids=document_ids,
            query_embedding=query_embedding,
            top_k=top_k_paragraphs,
            db=db
        )

        return summary_results, paragraph_results

    def enhanced_hybrid_search(
        self,
        case_id: UUID,
        query_embedding: List[float],
        query_text: str,
        top_k_summaries: int,
        top_k_paragraphs: int,
        db: Session,
        name_relevance_threshold: float = 0.75,
        paragraphs_per_relevant_doc: int = 5
    ) -> tuple[List[SummarySearchResult], List[ParagraphSearchResult]]:
        """
        Enhanced hybrid search that prioritizes documents with relevant names/summaries.

        If a document's name or summary is highly relevant (above threshold), include
        its top paragraphs even if they don't score high globally.

        Args:
            case_id: Case UUID to search within
            query_embedding: Query vector
            query_text: Original query text (for filename matching)
            top_k_summaries: Number of document summaries to retrieve
            top_k_paragraphs: Number of paragraphs to retrieve globally
            db: Database session
            name_relevance_threshold: Minimum similarity score for document-level match
            paragraphs_per_relevant_doc: Number of paragraphs to retrieve from each relevant document

        Returns:
            Tuple of (summary_results, paragraph_results) with enhanced coverage
        """
        logger.info(
            f"Enhanced hybrid search for case {case_id}: "
            f"top_{top_k_summaries} summaries, top_{top_k_paragraphs} paragraphs"
        )

        # Step 1: Regular hybrid search
        summary_results, paragraph_results = self.hybrid_search(
            case_id=case_id,
            query_embedding=query_embedding,
            top_k_summaries=top_k_summaries,
            top_k_paragraphs=top_k_paragraphs,
            db=db
        )

        # DETAILED LOGGING: Show all documents with selection marks
        if settings.logging_level.upper() == "PARTIAL":
            lines = []
            lines.append("=" * 80)
            lines.append("ALL DOCUMENTS EVALUATED (Summary Similarity)")
            lines.append("=" * 80)
            lines.append(f"{'Rank':<6} {'Selected':<10} {'Score':<8} {'Document'}")
            lines.append("-" * 80)
            for i, result in enumerate(summary_results, 1):
                is_highly_relevant = result.score >= name_relevance_threshold
                mark = "    *" if is_highly_relevant else "     "
                lines.append(
                    f"{i:<6} {mark:<10} {result.score:.4f}   {result.document_filename}"
                )
            lines.append("-" * 80)
            lines.append(f"* = Highly relevant (score >= {name_relevance_threshold})")
            lines.append("=" * 80)
            logger.info("\n" + "\n".join(lines))

            # DETAILED LOGGING: Show all paragraphs from selected documents
            lines = []
            lines.append("")
            lines.append("=" * 80)
            lines.append(f"GLOBAL PARAGRAPH SEARCH (Top {top_k_paragraphs} across all documents)")
            lines.append("=" * 80)

            # Get ALL paragraphs from the documents being searched
            document_ids = [result.document_id for result in summary_results]
            all_paragraphs = self._get_all_paragraphs_with_scores(
                document_ids=document_ids,
                query_embedding=query_embedding,
                db=db
            )

            # Create set of selected paragraph IDs for marking
            selected_paragraph_ids = {p.paragraph_id for p in paragraph_results}

            # Group paragraphs by document for better readability
            from collections import defaultdict
            paragraphs_by_doc = defaultdict(list)
            for para in all_paragraphs:
                paragraphs_by_doc[para.document_filename].append(para)

            # Show table for each document
            for doc_name, paras in paragraphs_by_doc.items():
                lines.append("")
                lines.append(f"Document: {doc_name}")
                lines.append("-" * 80)
                lines.append(f"{'Rank':<6} {'Selected':<10} {'Score':<8} {'Para':<6} {'Page':<6} {'Text Preview'}")
                lines.append("-" * 80)

                # Show only first 10 paragraphs per document
                for i, para in enumerate(paras[:10], 1):
                    is_selected = para.paragraph_id in selected_paragraph_ids
                    mark = "    *" if is_selected else "     "
                    text_preview = para.text[:100] + "..." if len(para.text) > 100 else para.text
                    text_preview = text_preview.replace('\n', ' ')
                    page = para.page_number or "N/A"

                    lines.append(
                        f"{i:<6} {mark:<10} {para.score:.4f}   ¶{para.paragraph_index:<5} {page:<6} {text_preview}"
                    )

                lines.append("-" * 80)

            lines.append("")
            lines.append(f"* = Selected for global top {top_k_paragraphs}")
            lines.append("=" * 80)
            logger.info("\n".join(lines))

        # Step 2: Find highly relevant documents by name/summary
        highly_relevant_docs = [
            result for result in summary_results
            if result.score >= name_relevance_threshold
        ]

        if not highly_relevant_docs:
            logger.info("No highly relevant documents found by name/summary")
            return summary_results, paragraph_results

        logger.info(
            f"Found {len(highly_relevant_docs)} highly relevant documents "
            f"(score >= {name_relevance_threshold})"
        )

        # Detailed logging for PARTIAL mode - show which docs are highly relevant
        if settings.logging_level.upper() == "PARTIAL":
            logger.info("=" * 80)
            logger.info("HIGHLY RELEVANT DOCUMENTS (Enhanced Search)")
            logger.info("=" * 80)
            for i, doc in enumerate(highly_relevant_docs, 1):
                logger.info(
                    f"  [{i}] {doc.document_filename}\n"
                    f"      Score: {doc.score:.4f} (>= {name_relevance_threshold} threshold)\n"
                    f"      Will retrieve top {paragraphs_per_relevant_doc} paragraphs"
                )
            logger.info("=" * 80)

        # Step 3: Retrieve top paragraphs from each highly relevant document
        enhanced_paragraphs = []
        existing_paragraph_ids = {p.paragraph_id for p in paragraph_results}

        for doc_result in highly_relevant_docs:
            # Get top paragraphs from this specific document
            doc_paragraphs = self.search_paragraphs(
                document_ids=[doc_result.document_id],
                query_embedding=query_embedding,
                top_k=paragraphs_per_relevant_doc,
                db=db
            )

            # Add paragraphs that aren't already in results
            for para in doc_paragraphs:
                if para.paragraph_id not in existing_paragraph_ids:
                    enhanced_paragraphs.append(para)
                    existing_paragraph_ids.add(para.paragraph_id)

        if enhanced_paragraphs:
            logger.info(f"Added {len(enhanced_paragraphs)} paragraphs from highly relevant documents")

            # Detailed logging for PARTIAL mode - show which paragraphs were added
            if settings.logging_level.upper() == "PARTIAL":
                lines = []
                lines.append("")
                lines.append("=" * 80)
                lines.append(f"ENHANCED SEARCH (From Highly Relevant Documents)")
                lines.append("=" * 80)

                # Get IDs of enhanced paragraphs for marking
                enhanced_paragraph_ids = {p.paragraph_id for p in enhanced_paragraphs}

                # Group by document
                from collections import defaultdict
                enhanced_by_doc = defaultdict(list)

                # Get all paragraphs from highly relevant documents with scores
                highly_relevant_doc_ids = [doc.document_id for doc in highly_relevant_docs]
                all_paras_from_relevant_docs = self._get_all_paragraphs_with_scores(
                    document_ids=highly_relevant_doc_ids,
                    query_embedding=query_embedding,
                    db=db
                )

                # Group by document
                for para in all_paras_from_relevant_docs:
                    enhanced_by_doc[para.document_filename].append(para)

                # Show table for each highly relevant document
                for doc_name, paras in enhanced_by_doc.items():
                    lines.append("")
                    lines.append(f"Document: {doc_name} (Highly Relevant)")
                    lines.append("-" * 80)
                    lines.append(f"{'Rank':<6} {'Added':<10} {'Score':<8} {'Para':<6} {'Page':<6} {'Text Preview'}")
                    lines.append("-" * 80)

                    # Show only first 10 paragraphs per document
                    for i, para in enumerate(paras[:10], 1):
                        is_added = para.paragraph_id in enhanced_paragraph_ids
                        mark = "    *" if is_added else "     "
                        text_preview = para.text[:100] + "..." if len(para.text) > 100 else para.text
                        text_preview = text_preview.replace('\n', ' ')
                        page = para.page_number or "N/A"

                        lines.append(
                            f"{i:<6} {mark:<10} {para.score:.4f}   ¶{para.paragraph_index:<5} {page:<6} {text_preview}"
                        )

                    lines.append("-" * 80)

                lines.append("")
                lines.append(f"* = Added to results (not already in global top {top_k_paragraphs})")
                lines.append("=" * 80)
                logger.info("\n".join(lines))

            # Combine and sort by score
            all_paragraphs = paragraph_results + enhanced_paragraphs
            all_paragraphs.sort(key=lambda x: x.score, reverse=True)

            # Cap at max_paragraphs_total
            if len(all_paragraphs) > settings.max_paragraphs_total:
                logger.info(
                    f"Capping paragraphs from {len(all_paragraphs)} to {settings.max_paragraphs_total}"
                )
                all_paragraphs = all_paragraphs[:settings.max_paragraphs_total]

            return summary_results, all_paragraphs

        return summary_results, paragraph_results


# Singleton instance
_search_service = None


def get_search_service() -> SearchService:
    """Get singleton search service instance."""
    global _search_service
    if _search_service is None:
        _search_service = SearchService()
    return _search_service
