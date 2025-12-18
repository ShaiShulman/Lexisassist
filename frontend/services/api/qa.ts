import { apiClient } from './client';
import type { Answer, QAHistoryResponse } from '@/types';

export const qaApi = {
  ask: (caseId: string, question: string, maxDocuments?: number) =>
    apiClient.post<Answer>(`/cases/${caseId}/qa`, {
      question,
      max_documents: maxDocuments
    }),

  getHistory: (caseId: string) =>
    apiClient.get<QAHistoryResponse>(`/cases/${caseId}/qa/history`),
};
