import { apiClient } from './client';
import type { Document, DocumentDetail, DocumentListResponse } from '@/types';

export const documentsApi = {
  list: (caseId: string) =>
    apiClient.get<DocumentListResponse>(`/cases/${caseId}/documents`),

  get: (documentId: string) =>
    apiClient.get<DocumentDetail>(`/documents/${documentId}`, {
      params: { include_paragraphs: true },
    }),

  upload: (caseId: string, files: File[], onProgress?: (progress: number) => void) => {
    const formData = new FormData();
    // Backend expects 'files' parameter for multiple uploads
    files.forEach((file) => {
      formData.append('files', file);
    });

    return apiClient.post<Array<{ id: string; original_filename: string; file_type: string; processing_status: string; message: string }>>(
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
