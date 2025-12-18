import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { qaApi } from '@/services/api/qa';

export function useQAHistory(caseId: string) {
  return useQuery({
    queryKey: ['qa', caseId],
    queryFn: async () => {
      const { data } = await qaApi.getHistory(caseId);
      return data;
    },
    enabled: !!caseId,
  });
}

export function useAskQuestion(caseId: string) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({question, maxDocuments}: {question: string; maxDocuments?: number}) =>
      qaApi.ask(caseId, question, maxDocuments),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['qa', caseId] });
    },
  });
}
