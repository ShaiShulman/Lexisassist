// Match backend schemas exactly

export interface Case {
  id: string;
  name: string;
  description: string | null;
  created_at: string;
  updated_at: string;
  document_count: number;
}

export interface DocumentEntity {
  id: string;
  document_id: string;
  entity_text: string;
  entity_type: 'PERSON' | 'ORG';
  frequency: number;
}

export interface ParagraphEntity {
  id: string;
  paragraph_id: string;
  entity_text: string;
  entity_type: 'PERSON' | 'ORG';
  frequency: number;
}

export interface DocumentSummary {
  id: string;
  document_id: string;
  document_date: string | null;
  title: string;
  description: string;
  summary: string;
  model: string;
  created_at: string;
}

export interface Paragraph {
  id: string;
  document_id: string;
  paragraph_index: number;
  text: string;
  page_number: number | null;
  bbox_x0: number | null;
  bbox_y0: number | null;
  bbox_x1: number | null;
  bbox_y1: number | null;
  page_width: number | null;
  page_height: number | null;
  entities: ParagraphEntity[];
}

export interface Document {
  id: string;
  case_id: string;
  original_filename: string;
  file_type: string;
  processing_status: 'PENDING' | 'PROCESSING' | 'COMPLETED' | 'ERROR';
  processing_step: string | null;
  error_message: string | null;
  created_at: string;
  updated_at: string;
  summary: DocumentSummary | null;
  entities: DocumentEntity[];
}

export interface DocumentDetail extends Document {
  paragraphs: Paragraph[];
}

export interface Citation {
  id: string;
  document_id: string;
  document_filename: string;
  paragraph_id: string;
  paragraph_index: number;
  paragraph_text: string;
  page_number: number | null;
  bbox_x0: number | null;
  bbox_y0: number | null;
  bbox_x1: number | null;
  bbox_y1: number | null;
  page_width: number | null;
  page_height: number | null;
  similarity_score: number;
  citation_order: number;
}

export interface Answer {
  query_id: string;
  question: string;
  answer: string;
  citations: Citation[];
  model: string;
  created_at: string;
}

// API Response types
export interface CaseListResponse {
  cases: Case[];
  total: number;
}

export interface DocumentListResponse {
  documents: Document[];
  total: number;
}

export interface QAHistoryResponse {
  queries: Answer[];
  total: number;
}
