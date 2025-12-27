"""Hybrid search service for document summaries and paragraphs."""
import logging
from typing import List, Dict, Tuple
from uuid import UUID
from dataclasses import dataclass

from sqlalchemy.orm import Session
from sqlalchemy import select, func, case

from app.db.models import DocumentSummary, Paragraph, Document, ParagraphEntity
from app.config import get_settings
from app.services.ner import get_ner_service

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
    bbox_x0: float | None = None
    bbox_y0: float | None = None
    bbox_x1: float | None = None
    bbox_y1: float | None = None
    page_width: float | None = None
    page_height: float | None = None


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
        # Note: We embed the summary field for semantic search
        stmt = (
            select(
                DocumentSummary.document_id,
                Document.original_filename,
                DocumentSummary.summary,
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
                summary_text=row.summary,  # Using summary field for semantic search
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
                Paragraph.bbox_x0,
                Paragraph.bbox_y0,
                Paragraph.bbox_x1,
                Paragraph.bbox_y1,
                Paragraph.page_width,
                Paragraph.page_height,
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
                score=1.0 - row.distance,  # Convert distance to similarity
                bbox_x0=row.bbox_x0,
                bbox_y0=row.bbox_y0,
                bbox_x1=row.bbox_x1,
                bbox_y1=row.bbox_y1,
                page_width=row.page_width,
                page_height=row.page_height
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

    def search_paragraphs_by_entities(
        self,
        case_id: UUID,
        entities: Dict[Tuple[str, str], int],
        document_ids: List[UUID] | None,
        top_k: int,
        db: Session,
        min_entity_matches: int = None
    ) -> List[ParagraphSearchResult]:
        """
        Search paragraphs that contain entities from the query.

        Scores paragraphs based on:
        - Number of matching entities (most important)
        - Frequency of entities in the paragraph
        - Type of entities (PERSON weighted higher than ORG)

        Args:
            case_id: Case to search within
            entities: Entities from question: {(text, type): frequency}
            document_ids: Optional list to scope search to specific documents
            top_k: Maximum results to return
            db: Database session
            min_entity_matches: Minimum matching entities to include paragraph

        Returns:
            List of ParagraphSearchResults scored by entity matching
        """
        if not entities:
            logger.info("No entities provided for entity search")
            return []

        # Use config default if not specified
        if min_entity_matches is None:
            min_entity_matches = settings.entity_search_min_matches

        # Extract entity texts from the dictionary
        entity_texts = [text for (text, _type) in entities.keys()]

        logger.info(
            f"Searching for paragraphs containing {len(entity_texts)} entities: "
            f"{', '.join(entity_texts[:5])}{'...' if len(entity_texts) > 5 else ''}"
        )

        # Build query to find paragraphs with matching entities
        stmt = (
            select(
                Paragraph.id,
                Paragraph.document_id,
                Document.original_filename,
                Paragraph.paragraph_index,
                Paragraph.text,
                Paragraph.page_number,
                Paragraph.bbox_x0,
                Paragraph.bbox_y0,
                Paragraph.bbox_x1,
                Paragraph.bbox_y1,
                Paragraph.page_width,
                Paragraph.page_height,
                func.count(func.distinct(ParagraphEntity.entity_text)).label('match_count'),
                func.sum(ParagraphEntity.frequency).label('total_frequency'),
                func.sum(
                    case((ParagraphEntity.entity_type == 'PERSON', 1), else_=0)
                ).label('person_count'),
                func.sum(
                    case((ParagraphEntity.entity_type == 'ORG', 1), else_=0)
                ).label('org_count')
            )
            .join(ParagraphEntity, Paragraph.id == ParagraphEntity.paragraph_id)
            .join(Document, Paragraph.document_id == Document.id)
            .where(
                Document.case_id == case_id,
                ParagraphEntity.entity_text.in_(entity_texts)
            )
            .group_by(
                Paragraph.id,
                Paragraph.document_id,
                Document.original_filename,
                Paragraph.paragraph_index,
                Paragraph.text,
                Paragraph.page_number,
                Paragraph.bbox_x0,
                Paragraph.bbox_y0,
                Paragraph.bbox_x1,
                Paragraph.bbox_y1,
                Paragraph.page_width,
                Paragraph.page_height
            )
            .having(func.count(func.distinct(ParagraphEntity.entity_text)) >= min_entity_matches)
        )

        # Optionally filter by document_ids
        if document_ids:
            stmt = stmt.where(Document.id.in_(document_ids))

        results = db.execute(stmt).all()

        # Calculate entity scores and build search results
        search_results = []
        for row in results:
            # Calculate weighted entity score
            entity_score = (
                (settings.entity_search_weight_matches * row.match_count) +
                (settings.entity_search_weight_frequency * (row.total_frequency or 0)) +
                (settings.entity_search_weight_person * (row.person_count or 0)) +
                (settings.entity_search_weight_org * (row.org_count or 0))
            )

            search_results.append({
                'paragraph_id': row.id,
                'document_id': row.document_id,
                'document_filename': row.original_filename,
                'paragraph_index': row.paragraph_index,
                'text': row.text,
                'page_number': row.page_number,
                'bbox_x0': row.bbox_x0,
                'bbox_y0': row.bbox_y0,
                'bbox_x1': row.bbox_x1,
                'bbox_y1': row.bbox_y1,
                'page_width': row.page_width,
                'page_height': row.page_height,
                'raw_score': entity_score,
                'match_count': row.match_count,
                'person_count': row.person_count or 0,
                'org_count': row.org_count or 0
            })

        # Sort by score descending
        search_results.sort(key=lambda x: x['raw_score'], reverse=True)

        # Normalize scores to 0-1 range
        if search_results:
            max_score = search_results[0]['raw_score']
            min_score = search_results[-1]['raw_score']
            score_range = max_score - min_score if max_score > min_score else 1.0

            for result in search_results:
                if score_range > 0:
                    result['score'] = (result['raw_score'] - min_score) / score_range
                else:
                    result['score'] = 1.0

        # Take top_k and convert to ParagraphSearchResult objects
        final_results = [
            ParagraphSearchResult(
                paragraph_id=r['paragraph_id'],
                document_id=r['document_id'],
                document_filename=r['document_filename'],
                paragraph_index=r['paragraph_index'],
                text=r['text'],
                page_number=r['page_number'],
                score=r['score'],
                bbox_x0=r.get('bbox_x0'),
                bbox_y0=r.get('bbox_y0'),
                bbox_x1=r.get('bbox_x1'),
                bbox_y1=r.get('bbox_y1'),
                page_width=r.get('page_width'),
                page_height=r.get('page_height')
            )
            for r in search_results[:top_k]
        ]

        logger.info(
            f"Found {len(final_results)} paragraphs by entity matching "
            f"(from {len(search_results)} total matches)"
        )

        # Detailed logging for PARTIAL mode
        if settings.logging_level.upper() == "PARTIAL" and final_results:
            logger.info("=" * 80)
            logger.info("ENTITY-BASED PARAGRAPH SEARCH")
            logger.info("=" * 80)
            for i, (result, raw) in enumerate(zip(final_results, search_results[:top_k]), 1):
                logger.info(
                    f"  [{i}] {result.document_filename}, ¶{result.paragraph_index}\n"
                    f"      Matching Entities: {raw['match_count']} "
                    f"(PERSON: {raw['person_count']}, ORG: {raw['org_count']})\n"
                    f"      Entity Score: {result.score:.4f}\n"
                    f"      Page: {result.page_number or 'Unknown'}"
                )
            logger.info("=" * 80)

        return final_results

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
                Paragraph.bbox_x0,
                Paragraph.bbox_y0,
                Paragraph.bbox_x1,
                Paragraph.bbox_y1,
                Paragraph.page_width,
                Paragraph.page_height,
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
                score=1.0 - row.distance,
                bbox_x0=row.bbox_x0,
                bbox_y0=row.bbox_y0,
                bbox_x1=row.bbox_x1,
                bbox_y1=row.bbox_y1,
                page_width=row.page_width,
                page_height=row.page_height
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

        # Step 1.5: Entity-based paragraph search (if enabled)
        entity_paragraphs = []
        if settings.enable_entity_search:
            try:
                # Extract entities from the query
                ner_service = get_ner_service()
                question_entities = ner_service.extract_entities(query_text, min_frequency=1)

                if question_entities:
                    logger.info(
                        f"Extracted {len(question_entities)} entities from question: "
                        f"{', '.join([f'{text} ({etype})' for (text, etype) in list(question_entities.keys())[:3]])}..."
                    )

                    # Search for paragraphs containing these entities
                    document_ids = [result.document_id for result in summary_results]
                    entity_paragraphs = self.search_paragraphs_by_entities(
                        case_id=case_id,
                        entities=question_entities,
                        document_ids=document_ids,
                        top_k=settings.entity_search_max_paragraphs,
                        db=db
                    )

                    if entity_paragraphs:
                        # Merge entity results with vector results
                        # Track which paragraphs we already have
                        existing_by_id = {p.paragraph_id: p for p in paragraph_results}
                        entity_by_id = {p.paragraph_id: p for p in entity_paragraphs}

                        # Calculate composite scores for paragraphs in both
                        # Add entity-only paragraphs with boosted score
                        merged_paragraphs = []
                        merged_ids = set()

                        for para in paragraph_results:
                            if para.paragraph_id in entity_by_id:
                                # Paragraph found by both methods - composite score
                                entity_para = entity_by_id[para.paragraph_id]
                                composite_score = (
                                    settings.entity_vector_weight * para.score +
                                    settings.entity_entity_weight * entity_para.score
                                )
                                # Create new result with composite score
                                merged_para = ParagraphSearchResult(
                                    paragraph_id=para.paragraph_id,
                                    document_id=para.document_id,
                                    document_filename=para.document_filename,
                                    paragraph_index=para.paragraph_index,
                                    text=para.text,
                                    page_number=para.page_number,
                                    score=composite_score,
                                    bbox_x0=para.bbox_x0,
                                    bbox_y0=para.bbox_y0,
                                    bbox_x1=para.bbox_x1,
                                    bbox_y1=para.bbox_y1,
                                    page_width=para.page_width,
                                    page_height=para.page_height
                                )
                                merged_paragraphs.append(merged_para)
                            else:
                                # Vector-only paragraph
                                merged_paragraphs.append(para)
                            merged_ids.add(para.paragraph_id)

                        # Add entity-only paragraphs
                        for para in entity_paragraphs:
                            if para.paragraph_id not in merged_ids:
                                # Apply boost factor for entity-only matches
                                boosted_para = ParagraphSearchResult(
                                    paragraph_id=para.paragraph_id,
                                    document_id=para.document_id,
                                    document_filename=para.document_filename,
                                    paragraph_index=para.paragraph_index,
                                    text=para.text,
                                    page_number=para.page_number,
                                    score=para.score * settings.entity_only_boost,
                                    bbox_x0=para.bbox_x0,
                                    bbox_y0=para.bbox_y0,
                                    bbox_x1=para.bbox_x1,
                                    bbox_y1=para.bbox_y1,
                                    page_width=para.page_width,
                                    page_height=para.page_height
                                )
                                merged_paragraphs.append(boosted_para)

                        # Re-sort by composite scores
                        merged_paragraphs.sort(key=lambda x: x.score, reverse=True)

                        # Update paragraph_results with merged results
                        paragraph_results = merged_paragraphs

                        logger.info(
                            f"After entity merging: {len(paragraph_results)} total paragraphs "
                            f"({len([p for p in entity_paragraphs if p.paragraph_id not in existing_by_id])} "
                            f"added from entity search)"
                        )
                else:
                    logger.info("No entities extracted from question, skipping entity search")

            except Exception as e:
                logger.error(f"Entity search failed: {e}", exc_info=True)
                # Continue with vector results only
        else:
            logger.debug("Entity search is disabled")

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
