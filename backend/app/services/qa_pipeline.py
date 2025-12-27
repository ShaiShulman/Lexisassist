"""Q&A pipeline service using RAG (Retrieval-Augmented Generation)."""
import logging
import re
from typing import List
from uuid import UUID
from dataclasses import dataclass

from openai import OpenAI
from sqlalchemy.orm import Session

from app.db.models import Query, QueryCitation
from app.services.embeddings import get_embeddings_service
from app.services.search import get_search_service, ParagraphSearchResult
from app.config import get_settings
from app.utils.prompts import get_qa_system_prompt

logger = logging.getLogger(__name__)

settings = get_settings()


@dataclass
class Citation:
    """Citation to a paragraph."""
    document_id: UUID
    document_filename: str
    paragraph_id: UUID
    paragraph_index: int
    paragraph_text: str
    page_number: int | None
    bbox_x0: float | None
    bbox_y0: float | None
    bbox_x1: float | None
    bbox_y1: float | None
    page_width: float | None
    page_height: float | None
    similarity_score: float


@dataclass
class QAResult:
    """Result from Q&A pipeline."""
    query_id: UUID
    question: str
    answer: str
    citations: List[Citation]
    model: str
    tokens_used: int


class QAPipeline:
    """Service for question-answering using RAG."""

    def __init__(self):
        """Initialize Q&A pipeline with required services."""
        self.embeddings_service = get_embeddings_service()
        self.search_service = get_search_service()
        self.llm_client = OpenAI(api_key=settings.openai_api_key)
        self.model = settings.llm_model
        self.qa_system_prompt = get_qa_system_prompt()

    def answer_question(
        self,
        case_id: UUID,
        question: str,
        db: Session,
        top_k_summaries: int | None = None,
        top_k_paragraphs: int = 30
    ) -> QAResult:
        """
        Answer a question about case documents using RAG.

        Args:
            case_id: Case UUID
            question: Question to answer
            db: Database session
            top_k_summaries: Number of document summaries to consider (defaults to config.max_documents_for_qa)
            top_k_paragraphs: Number of paragraphs to retrieve

        Returns:
            QAResult with answer and citations

        Raises:
            Exception: If Q&A fails
        """
        # Use config default if not specified
        if top_k_summaries is None:
            top_k_summaries = settings.max_documents_for_qa

        logger.info(f"Answering question for case {case_id}: {question}")
        logger.info(f"Searching top {top_k_summaries} documents")

        try:
            # Step 1: Embed the question
            logger.info("Step 1: Embedding question")
            question_embedding = self.embeddings_service.embed_text(question)

            # Step 2: Hybrid search (enhanced or regular based on settings)
            if settings.use_enhanced_document_search:
                logger.info("Step 2: Performing enhanced hybrid search")
                summary_results, paragraph_results = self.search_service.enhanced_hybrid_search(
                    case_id=case_id,
                    query_embedding=question_embedding,
                    query_text=question,
                    top_k_summaries=top_k_summaries,
                    top_k_paragraphs=top_k_paragraphs,
                    db=db,
                    name_relevance_threshold=settings.document_relevance_threshold,
                    paragraphs_per_relevant_doc=settings.paragraphs_per_relevant_doc
                )
            else:
                logger.info("Step 2: Performing regular hybrid search")
                summary_results, paragraph_results = self.search_service.hybrid_search(
                    case_id=case_id,
                    query_embedding=question_embedding,
                    top_k_summaries=top_k_summaries,
                    top_k_paragraphs=top_k_paragraphs,
                    db=db
                )

            if not paragraph_results:
                # No relevant paragraphs found
                logger.warning(f"No relevant paragraphs found for question: {question}")
                return self._create_no_results_response(case_id, question, db)

            # Step 3: Build context with citations
            logger.info(f"Step 3: Building context from {len(paragraph_results)} paragraphs")

            # Detailed logging for PARTIAL mode - show final selected paragraphs
            if settings.logging_level.upper() == "PARTIAL":
                logger.info("=" * 80)
                logger.info("FINAL PARAGRAPHS SELECTED FOR PROMPT")
                logger.info("=" * 80)
                for i, result in enumerate(paragraph_results, 1):
                    text_preview = result.text[:150] + "..." if len(result.text) > 150 else result.text
                    logger.info(
                        f"  [{i}] Document: {result.document_filename}, ¶{result.paragraph_index}\n"
                        f"      Chunk ID: {result.paragraph_id}\n"
                        f"      Page: {result.page_number or 'Unknown'}\n"
                        f"      Similarity Score: {result.score:.4f}\n"
                        f"      Text: {text_preview}"
                    )
                logger.info("=" * 80)
                logger.info(f"Total: {len(paragraph_results)} paragraphs will be sent to LLM")
                logger.info("=" * 80)

            context = self._build_context(paragraph_results)

            # Step 4: Generate answer using LLM
            logger.info("Step 4: Generating answer with LLM")
            answer, tokens_used = self._generate_answer(question, context)

            # Step 5: Extract citations from answer
            logger.info("Step 5: Extracting citations from answer")
            citations = self._extract_citations(answer, paragraph_results)

            # Step 6: Store query and citations in database
            logger.info("Step 6: Storing query and citations")
            query = Query(
                case_id=case_id,
                question=question,
                answer=answer,
                model=self.model,
                tokens_used=tokens_used
            )
            db.add(query)
            db.flush()  # Get query ID

            # Create citation records
            for i, citation in enumerate(citations):
                query_citation = QueryCitation(
                    query_id=query.id,
                    document_id=citation.document_id,
                    paragraph_id=citation.paragraph_id,
                    similarity_score=citation.similarity_score,
                    citation_order=i
                )
                db.add(query_citation)

            db.commit()

            logger.info(f"Successfully answered question with {len(citations)} citations")

            return QAResult(
                query_id=query.id,
                question=question,
                answer=answer,
                citations=citations,
                model=self.model,
                tokens_used=tokens_used
            )

        except Exception as e:
            logger.error(f"Error answering question: {e}", exc_info=True)
            db.rollback()
            raise

    def _build_context(self, paragraph_results: List[ParagraphSearchResult]) -> str:
        """Build context string from paragraph results with citation labels."""
        context_parts = []

        for i, result in enumerate(paragraph_results, start=1):
            # Create citation label
            doc_id_short = str(result.document_id)[:8]
            label = f"[Doc {doc_id_short}, ¶{result.paragraph_index}]"

            # Add to context
            context_parts.append(
                f"{label}\n"
                f"Document: {result.document_filename}\n"
                f"Page: {result.page_number or 'Unknown'}\n"
                f"{result.text}\n"
            )

        return "\n---\n".join(context_parts)

    def _generate_answer(self, question: str, context: str) -> tuple[str, int]:
        """
        Generate answer using LLM.

        Returns:
            Tuple of (answer text, tokens used)
        """
        user_prompt = f"""Question: {question}

Context from relevant documents:

{context}

Please answer the question based ONLY on the provided context. Remember to cite your sources using the [Doc ID, ¶N] format provided in the context."""

        # Build request parameters
        request_params = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": self.qa_system_prompt},
                {"role": "user", "content": user_prompt}
            ]
        }

        # Only add temperature/max_tokens for non-GPT-5 models
        # GPT-5 models don't support these parameters
        if not self.model.startswith("gpt-5"):
            request_params["temperature"] = settings.llm_temperature
            request_params["max_tokens"] = settings.llm_max_tokens

        response = self.llm_client.chat.completions.create(**request_params)

        answer = response.choices[0].message.content.strip()

        if not answer:
            raise ValueError("LLM returned empty answer")

        # Extract token usage from response
        tokens_used = response.usage.total_tokens if response.usage else 0

        return answer, tokens_used

    def _extract_citations(
        self,
        answer: str,
        paragraph_results: List[ParagraphSearchResult]
    ) -> List[Citation]:
        """
        Extract citations from answer text and match to paragraph results.

        Looks for patterns like [Doc abc123, ¶5] in the answer.
        """
        # Pattern to match citations: [Doc {id}, ¶{index}]
        citation_pattern = r'\[Doc ([a-f0-9]+), ¶(\d+)\]'
        matches = re.findall(citation_pattern, answer)

        citations = []
        seen_paragraphs = set()

        for doc_id_short, para_index_str in matches:
            para_index = int(para_index_str)

            # Find matching paragraph result
            for result in paragraph_results:
                if (
                    str(result.document_id).startswith(doc_id_short)
                    and result.paragraph_index == para_index
                    and result.paragraph_id not in seen_paragraphs
                ):
                    citations.append(Citation(
                        document_id=result.document_id,
                        document_filename=result.document_filename,
                        paragraph_id=result.paragraph_id,
                        paragraph_index=result.paragraph_index,
                        paragraph_text=result.text,
                        page_number=result.page_number,
                        bbox_x0=result.bbox_x0,
                        bbox_y0=result.bbox_y0,
                        bbox_x1=result.bbox_x1,
                        bbox_y1=result.bbox_y1,
                        page_width=result.page_width,
                        page_height=result.page_height,
                        similarity_score=result.score
                    ))
                    seen_paragraphs.add(result.paragraph_id)
                    break

        # If no citations were extracted, use top paragraphs as fallback
        if not citations and paragraph_results:
            logger.warning("No citations found in answer, using top paragraphs as fallback")
            for result in paragraph_results[:3]:
                citations.append(Citation(
                    document_id=result.document_id,
                    document_filename=result.document_filename,
                    paragraph_id=result.paragraph_id,
                    paragraph_index=result.paragraph_index,
                    paragraph_text=result.text,
                    page_number=result.page_number,
                    bbox_x0=result.bbox_x0,
                    bbox_y0=result.bbox_y0,
                    bbox_x1=result.bbox_x1,
                    bbox_y1=result.bbox_y1,
                    page_width=result.page_width,
                    page_height=result.page_height,
                    similarity_score=result.score
                ))

        return citations

    def _create_no_results_response(
        self,
        case_id: UUID,
        question: str,
        db: Session
    ) -> QAResult:
        """Create response when no relevant documents are found."""
        answer = (
            "I couldn't find any relevant information in the case documents to answer your question. "
            "This could mean:\n"
            "1. The information isn't present in the uploaded documents\n"
            "2. The documents are still being processed\n"
            "3. The question might need to be rephrased\n\n"
            "Please try asking a different question or ensure all relevant documents have been uploaded."
        )

        # Store query
        query = Query(
            case_id=case_id,
            question=question,
            answer=answer,
            model=self.model,
            tokens_used=0  # No LLM call made
        )
        db.add(query)
        db.commit()

        return QAResult(
            query_id=query.id,
            question=question,
            answer=answer,
            citations=[],
            model=self.model,
            tokens_used=0
        )


# Singleton instance
_qa_pipeline = None


def get_qa_pipeline() -> QAPipeline:
    """Get singleton Q&A pipeline instance."""
    global _qa_pipeline
    if _qa_pipeline is None:
        _qa_pipeline = QAPipeline()
    return _qa_pipeline
