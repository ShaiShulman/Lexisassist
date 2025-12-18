import { apiClient } from './client';
import type { Document, DocumentDetail, DocumentListResponse } from '@/types';

export const documentsApi = {
  list: (caseId: string) =>
    apiClient.get<DocumentListResponse>(`/cases/${caseId}/documents`),

  get: (documentId: string) =>
    apiClient.get<DocumentDetail>(`/documents/${documentId}`, {
      params: { include_paragraphs: true },
    }),

  upload: (caseId: string, file: File, onProgress?: (progress: number) => void) => {
    const formData = new FormData();
    formData.append('file', file);

    return apiClient.post<{ id: string; processing_status: string }>(
      `/cases/${caseId}/documents/upload`,
      formData,
      {
        headers: { 'Content-Type': 'multipart/form-data' },
        onUploadProgress: (progressEvent) => {
          if (progressEvent.total) {
            const progress = (progressEvent.loaded / progressEvent.total) * 100;
            onProgress?.(progress);
          }
        },
      }
    );
  },

  delete: (documentId: string) => apiClient.delete(`/documents/${documentId}`),
};
