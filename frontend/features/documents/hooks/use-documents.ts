import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { documentsApi } from '@/services/api/documents';

export function useDocuments(caseId: string) {
  return useQuery({
    queryKey: ['documents', caseId],
    queryFn: async () => {
      const { data } = await documentsApi.list(caseId);
      return data;
    },
    enabled: !!caseId,
    refetchInterval: (query) => {
      // Auto-refetch if any documents are processing
      const hasProcessing = query.state.data?.documents?.some(
        (d) => d.processing_status === 'PENDING' || d.processing_status === 'PROCESSING'
      );
      return hasProcessing ? 2000 : false; // Poll every 2 seconds
    },
  });
}

export function useDocument(documentId: string) {
  return useQuery({
    queryKey: ['documents', documentId],
    queryFn: async () => {
      const { data } = await documentsApi.get(documentId);
      return data;
    },
    enabled: !!documentId,
    refetchInterval: (query) => {
      // Auto-refetch while processing
      const status = query.state.data?.processing_status;
      const isProcessing = status === 'PENDING' || status === 'PROCESSING';
      return isProcessing ? 2000 : false;
    },
  });
}

export function useUploadDocument(caseId: string) {
  const queryClient = useQueryClient();
  const [uploadProgress, setUploadProgress] = useState(0);

  const mutation = useMutation({
    mutationFn: (files: File[]) => documentsApi.upload(caseId, files, setUploadProgress),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['documents', caseId] });
      queryClient.invalidateQueries({ queryKey: ['cases', caseId] });
      setUploadProgress(0);
    },
  });

  return { ...mutation, uploadProgress };
}

export function useDeleteDocument(caseId: string) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: documentsApi.delete,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['documents', caseId] });
      queryClient.invalidateQueries({ queryKey: ['cases', caseId] });
    },
  });
}
